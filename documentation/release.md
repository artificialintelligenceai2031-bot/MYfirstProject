# Pibzu Google Play release guide

**Public launch is blocked.** These steps prepare an adult-only internal review. Posting source on GitHub does not authorize spending, enrolling children, activating production services or submitting a build to Google Play. Obtain separate approval from the owner for those actions.

## 1. Establish ownership

- Verify title, trademark, mascot, fonts, voice, music, generated media and distribution rights. Confirm that the intended operator controls the domain, package `com.pibzu.app`, Google Cloud and Firebase projects, Play Console account and signing process. The proposed name and domains have not been cleared.
- Have the authorized owner [register a developer account](https://support.google.com/googleplay/android-developer/answer/6112435), complete identity, organization, contact, device and any other required verification, and secure recovery with multiple authorized adults. Limit release access to named maintainers with strong authentication.
- Choose the appropriate account type, create the app under the verified organization and choose English as the default listing language. Confirm the package before first upload. Review [the current target API requirement](https://developer.android.com/google/play/requirements/target-sdk) and Play Console notices, including testing eligibility and supported form factors, on the submission date. A successful Gradle build does not establish eligibility.

## 2. Decide where the app may operate

Start with no production territories. For each proposed market, record the operator, reviewer, date, audience age bands, authority, notification deadlines, available moderation languages, rights, applicable terms, data locations, vendor contracts, transfer mechanism, verification method, retention schedule and evidence of technical enforcement. Obtain a qualified local review and any required translations. Test restrictions outside the store as well as in the app. If a country rule cannot be enforced, keep that territory closed.

| Market | Items for independent review | Primary starting points |
| --- | --- | --- |
| India | Applicable DPDP Act and Rules commencement dates, child definition, verifiable parental consent, permitted processing and exemptions, tracking and advertising restrictions, grievance and breach duties | [Ministry of Electronics and IT](https://www.meity.gov.in/), [India Code](https://www.indiacode.nic.in/) |
| United States | Child-directed service assessment, amended COPPA obligations, direct parental notices, verified permission, separate disclosures where required, collection limits, written security and deletion programs, state youth privacy laws | [FTC children's privacy guidance](https://www.ftc.gov/business-guidance/privacy-security/childrens-privacy), [16 CFR Part 312](https://www.ecfr.gov/current/title-16/chapter-I/subchapter-C/part-312) |
| EEA | Lawful basis per purpose, risk assessment and DPIA, Article 8 where applicable, member-state differences, child-readable notices, data transfers and data subject rights. Determine intermediary status and Digital Services Act safeguards for minors, complaints and transparency | [GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj), [Digital Services Act](https://eur-lex.europa.eu/eli/reg/2022/2065/oj) |
| Other territories | Local age and consent, youth design, platform safety, education, copyright, disclosure, accessibility, data residency and emergency obligations | Obtain current local regulator guidance and legal sign-off |

References are starting points for review. This repository contains no determination of legal compliance. Make the service's English interface independent of device settings while honoring local disclosure and accessibility requirements.

## 3. Prepare a signed build

1. Separate development, staging and production projects, accounts, storage, URLs and billing. Configure a production HTTPS API, an HTTPS policy page and a verified App Links host. Follow [Android setup](../android-app/README.md) for the SDK and public client configuration. Restrict Firebase client keys to intended applications and APIs. Never embed a private service credential, signing key, refresh token or signing password in the app.
2. Enroll in [Play App Signing](https://developer.android.com/studio/publish/app-signing). Use a separate upload key under controlled custody. With approval, create it once on a trusted signing host. Keep it in an encrypted store outside the checkout. Use interactive prompts or an approved signing service. Back it up and test recovery. Do not log passwords.

```sh
# UPLOAD_KEY must be a new, protected path outside the checkout.
keytool -genkeypair -keystore "$UPLOAD_KEY" -alias pibzu-upload \
  -keyalg RSA -keysize 4096 -validity 10000
keytool -list -v -keystore "$UPLOAD_KEY" -alias pibzu-upload
```

3. Register the app with Firebase. Enable Google as the sign-in provider. Match the project, package and web OAuth client. Register SHA-1 and SHA-256 for the relevant test and Play signing certificates in their respective environments. The certificate on a Play-delivered build can differ from the upload certificate. Configure HTTPS `/.well-known/assetlinks.json` with the production **app-signing** SHA-256 fingerprint and package, then [verify App Links](https://developer.android.com/training/app-links/verify-android-applinks). Do not publish development fingerprints on production domains.
   Register the Android app in Firebase App Check with Play Integrity and link its Play Console project. Use a Play internal test track with a registered signing fingerprint. With `PIBZU_APP_CHECK=1` and the [approved App IDs](../infrastructure/README.md#configure-app-check-before-traffic) on an isolated backend, check that a signed-in parent can switch profiles and play protected media. Verify that omitting or altering the App Check token yields HTTP 401 for protected endpoints. Check guest playback separately. Verify all clients before requiring attestation on a shared backend.

   Supply `pibzu.api`, `pibzu.host`, `pibzu.policy`, `pibzu.webClientId`, `pibzu.firebaseAppId`, `pibzu.firebaseApiKey` and `pibzu.firebaseProject` through local Gradle properties. The build checks required values and formats. It cannot confirm domain ownership, Firebase registration or signing. CI uses synthetic values in `android-app/check-release.sh` for compilation only. Never distribute that bundle.

4. Increase `versionCode` for each upload. Set the human-readable version, release API, Firebase values, verified host and policy URL. Check the merged release manifest, permissions and resulting artifact. Reject development endpoints, example domains and debug trust settings. Run the repository checks and build from a clean tagged revision.

```sh
cd android-app
./gradlew --no-daemon test lint assembleDebug :app:verifyReleaseBundle
```

The bundle task inspects the packaged protobuf manifest. It checks the package, version code, SDK levels, verified HTTPS link, permission list, cleartext and backup settings. Review any SDK permission changes before changing the allowlist. Existing permissions include biometric and fingerprint APIs from Android credentials, Google services configuration access, connectivity and background work. Confirm what is actually used on a device.

5. When Gradle emits an unsigned AAB, sign it **once** on the signing host. `SIGNED_AAB` must be a fresh artifact path. Do not use APK signing commands for bundles. If release signing is already configured, verify that artifact directly.

```sh
jarsigner -keystore "$UPLOAD_KEY" -signedjar "$SIGNED_AAB" \
  app/build/outputs/bundle/release/app-release.aab pibzu-upload
jarsigner -verify -verbose -certs "$SIGNED_AAB"
keytool -printcert -jarfile "$SIGNED_AAB"
sha256sum "$SIGNED_AAB"
```

For an externally signed copy, preserve the exact unsigned bundle from the successful verification step. Obtain the approved upload certificate SHA-256 fingerprint independently from the operator. From `android-app` run the following with JDK 17.

```sh
java VerifyUpload.java app/build/outputs/bundle/release/app-release.aab "$SIGNED_AAB" "$APPROVED_UPLOAD_SHA256"
```

The verifier checks the certificate, signed entries and byte equality of the payload against the original. It never asks for a private key. CI exercises this comparison with an ephemeral test certificate and synthetic app settings. Never submit the fixture or copy the fingerprint from an untrusted candidate.

Check the signer fingerprint against the approved upload certificate and investigate verification warnings. Keep the signed artifact, checksums, provenance, mapping files, test results and approvals in restricted release storage. Never commit release keys or publish debug builds to families.

## 4. Complete the listing and policy forms

- Use [the English listing draft](store.md) only after matching every claim to the release build. Prepare the icon, feature graphic and real screenshots. Verify [current asset requirements](https://support.google.com/googleplay/android-developer/answer/9866151).
- Publish reviewed [family policies](../legal/README.md) on an accessible operator-controlled site. Make the privacy policy and web deletion request route available without installing the app. Exercise both in-app and [web account deletion](https://support.google.com/googleplay/android-developer/answer/13327111) through completion.
- In Play Console, declare each actual audience age group, child-directed use and supported countries. Complete the content rating questionnaire with truthful descriptions of generation, UGC, moderation and interaction features. Declare ads accurately. Keep the first release ad-free. Exclude payments from the child experience. Any future plan requires separate billing and child-safety review.
- Audit all SDKs, permissions, actual network traffic and data handling in guest, parent, child and creator flows. Map data collected, shared, optional, ephemeral or linked, encryption, deletion and purpose to [Data safety](https://support.google.com/googleplay/android-developer/answer/10787469). Include authentication, analytics, diagnostics, media delivery, abuse reporting and subprocessors where applicable.
- Recheck [Families requirements](https://support.google.com/googleplay/android-developer/answer/9893335), [UGC policy](https://support.google.com/googleplay/android-developer/answer/9876937) and [Developer Program Policies](https://play.google.com/about/developer-content-policy/). Review generated content, applicable child safety standards, published safety contacts, reporting, blocking, review capacity, enforcement and appeals. Provide Play reviewers a sanctioned adult test path with synthetic data and instructions via the private app access form. Keep production authentication intact.

## 5. Test, decide and monitor

Start with internal adult testers. Exercise a Play-signed installation, upgrades, offline transitions, Google login, App Links, withdrawal, deletion, moderation, emergency stop and recovery. Inspect Play pre-launch reports and devices with low memory and slow connections. Address [closed testing requirements](https://support.google.com/googleplay/android-developer/answer/14151465) for the account. Restrict any research with minors to the separate approved [research protocol](usability.md).

After the release checks pass, obtain written approvals from safeguarding, privacy, security, content, operations and the app owner. Use managed publishing if available. Restrict the first launch by territory and use staged rollout for eligible updates. Monitor crashes, ANRs, delivery failures, accessibility reports, review queues, safety reports, privacy requests and cost. A critical safety concern requires immediate containment and a rollout halt. Store changes cannot recall installed copies, so enforce restrictions on the service too. Recover with a reviewed, higher-version build. Reassess all gates before adding countries or features.
