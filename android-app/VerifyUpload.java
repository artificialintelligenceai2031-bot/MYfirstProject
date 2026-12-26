import java.io.*;
import java.security.MessageDigest;
import java.security.cert.X509Certificate;
import java.util.*;
import java.util.jar.*;

// JDK 17. Verify an externally signed copy against the reviewed, unsigned bundle.
class VerifyUpload {
    static void require(boolean condition, String reason) {
        if (!condition) throw new IllegalArgumentException(reason);
    }

    static Map<String, JarEntry> payload(JarFile file) {
        Map<String, JarEntry> result = new HashMap<>();
        Set<String> names = new HashSet<>();
        for (var entry : Collections.list(file.entries())) {
            var name = entry.getName();
            require(names.add(name), "Duplicate bundle entry");
            if (entry.isDirectory() || name.matches("(?i)META-INF/(MANIFEST[.]MF|[^/]+[.](SF|RSA|DSA|EC))")) continue;
            result.put(name, entry);
        }
        require(result.keySet().containsAll(List.of("BundleConfig.pb", "base/manifest/AndroidManifest.xml",
                "base/dex/classes.dex")), "Missing required AAB files");
        return result;
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 3, "Expected reviewed.aab signed.aab approved-certificate-sha256");
        String approved = args[2].replace(":", "");
        require(approved.matches("[a-fA-F0-9]{64}"), "Invalid certificate fingerprint");
        try (var reviewed = new JarFile(args[0], true); var signed = new JarFile(args[1], true)) {
            var expected = payload(reviewed);
            var actual = payload(signed);
            require(expected.keySet().equals(actual.keySet()), "Bundle files changed");
            X509Certificate certificate = null;
            byte[] buffer = new byte[65536];
            byte[] reference = new byte[65536];
            for (var entry : actual.values()) {
                var original = expected.get(entry.getName());
                require(entry.getSize() == original.getSize(), "Bundle size changed");
                try (var left = reviewed.getInputStream(original); var right = signed.getInputStream(entry)) {
                    int count;
                    while ((count = right.read(buffer)) != -1) {
                        require(left.readNBytes(reference, 0, count) == count &&
                                Arrays.equals(reference, 0, count, buffer, 0, count), "Bundle contents changed");
                    }
                    require(left.read() == -1, "Missing bundle data");
                }
                require(original.getCodeSigners() == null, "Reference must be the unsigned build");
                var signers = entry.getCodeSigners();
                require(signers != null && signers.length == 1, "Missing or multiple signers");
                var cert = (X509Certificate)signers[0].getSignerCertPath().getCertificates().get(0);
                if (certificate == null) {
                    certificate = cert;
                    cert.checkValidity();
                    require(!cert.getSubjectX500Principal().getName().toLowerCase(Locale.ROOT).contains("cn=android debug"),
                            "Debug certificate rejected");
                    var digest = MessageDigest.getInstance("SHA-256").digest(cert.getEncoded());
                    require(HexFormat.of().formatHex(digest).equalsIgnoreCase(approved), "Unapproved upload certificate");
                } else require(certificate.equals(cert), "Inconsistent bundle signer");
            }
            System.out.println("Verified upload certificate and " + actual.size() + " signed payload files.");
        }
    }
}
