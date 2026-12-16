# English Play Store listing draft

For review after product verification. Remove unsupported claims and check the live Play Console length and asset rules before submission.

## App name

Pibzu – AI Shorts for Kids

## Short description

Explore short animated stories, science and fun quizzes together.

## Full description

Little Videos. Big Wonders.

What can you discover in a few moments? Explore a new idea with Pibu through short AI animations. Pause to talk about what you see, watch a favorite again or take a break.

**Watch together**  
Start with a few all-ages videos. Choose the next story at your own pace.

**Follow your curiosity**  
Explore topics, find a favorite and try a short quiz. You can always skip a question and come back another time.

**Make room for family choices**  
Parents and guardians manage child profiles and viewing preferences. A parent uses Google sign-in and completes verification and consent before creating a child profile.

Pibzu starts in English. Available video languages and topics depend on the collection. Streaming requires an internet connection and may use mobile data.

Watch. Learn. Imagine.

## Artwork and capture plan

| Asset | Production checklist |
| --- | --- |
| Store icon | Export the original Pibu artwork at 512 × 512 as a suitable PNG. Check mask, padding, contrast and current size constraints. Separate it from the Android adaptive icon |
| Feature graphic | Compose a 1024 × 500 image around Pibu and the wordmark. Keep essential details clear of cropping and playback overlays |
| Phone screenshots | Capture real portrait screens from the reviewed Android build in English. Prefer consistent 1080 × 1920 PNG captures. Clean personal data from the test setup before capture |
| Larger devices | Capture any advertised tablet or other supported form factor on that layout. Verify each display independently |

Suggested capture order is the Home player with a reviewed video, Explore topics, a Learn collection, optional quiz feedback, Saved with synthetic items and parent settings with a synthetic profile. Keep child identifiers, credentials, real family information, unreviewed uploads and staff tools out of the images. Do not substitute web screenshots or mockups for the shipping Android UI.

With an authorized, connected test device showing the intended screen, capture a new file in approved private storage and review it before releasing it.

```sh
adb devices
adb -s "$DEVICE_SERIAL" exec-out screencap -p > "$CAPTURE_DIR/home.png"
```

Check resolution, orientation and legibility. Review rights for each pictured asset. Confirm all captions match shipping functionality. The plan itself contains no store screenshots.
