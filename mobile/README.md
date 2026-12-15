# PLATERA mobile

See the [root setup guide](../README.md) for running the Android app. The shared theme, session, API client and router live under `lib/core`. Feature owners register their route lists there through a shared change reviewed by the project lead. Refer to [mobile conventions](../docs/CODING_STANDARDS.md).

The app opens as a guest and checks the live Java endpoint on demand. Once authentication lands, resolve a session from the Java profile response and feed it to the existing session provider.
