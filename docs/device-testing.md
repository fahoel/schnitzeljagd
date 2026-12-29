# Android device test checklist

The automated tests cannot exercise GPS, camera or permissions. Run these on a real device with
Android 10 or later. `adb logcat -s python` shows the app log.

## Permissions

- [ ] First start asks for location; allowing "precise" shows your position on the map
- [ ] Denying shows a message and "Enable location"; the button asks again
- [ ] Choosing only "approximate" does not allow completing a checkpoint
- [ ] Turning GPS off shows a message; turning it on recovers

## Capture

- [ ] "Take photo" away from a checkpoint shows the distance and does not open the camera
- [ ] At a checkpoint the system camera opens, and accepting the picture completes it
- [ ] Cancelling in the camera completes nothing and shows "Capture cancelled"
- [ ] The photo is upright in the gallery, in portrait and landscape
- [ ] No extra picture is left behind in the phone's gallery app
- [ ] Returning from the camera keeps the app state

## Persistence and offline

- [ ] Force-stop and restart: progress and photos are still there
- [ ] In flight mode the capture flow works and the photo is listed as not uploaded

## Checkpoints

- [ ] Each checkpoint can be completed from a sensible public spot
- [ ] Adjust coordinates and radius in `src/utils/hannover_hunt.py` where it cannot
