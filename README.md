# RollBench 0.1

A home putting monitor for a single overhead USB camera. It measures initial ball motion, estimates planar putter motion from two white dots and can send putts to a local GSPro Open Connect v1 session. Standalone analysis works without GSPro. This is experimental software with no affiliation with GSPro, ELP or Science & Motion.

## Get a result now

- Generate the standalone viewer with `python make_review.py`, then open the generated **RollBench-Review.html** in a browser to inspect six synthetic putts. Click any row and switch the plot among overhead path, face rotation and ball travel. The same generated file opens your exported sessions without an internet connection. The generated HTML is a build output and is not tracked in git.
- The printed guide is a release artifact: it is not tracked in git and has not been released yet (see docs/PROVENANCE.md), so this checkout does not contain printable marker strips. Lay out the marks from the millimetre coordinates in `rollbench/vision.py` (`MARKS`) instead.
- Extract this folder to a writable location on a Windows PC. Install 64-bit [Python 3.12 or 3.11](https://www.python.org/downloads/windows/) with the Python launcher. Double-click **Start-RollBench.cmd**. The first run needs internet for the two Python packages. The launcher uses a local virtual environment and opens the dashboard in your browser. Leave the console open while measuring.
- The startup demo measures rendered frames through the real detector. Expect approximately 4.25 mph at +1.30°. Demo and video shots are blocked from GSPro. The dedicated **Check-ELP.cmd** compares camera modes after first installation. Close other camera clients and stop capture first.
- Select **USB camera** and the ELP camera index. Start with MJPG at 1280 × 720 and 200 fps. Use a direct USB 3 connection. Check actual size and arrival rate. A driver can ignore any preset. Try YUY2, 1200p120, a lower rate, or Driver default if capture fails.
- Secure a rigid overhead support away from the player and route cables outside the stroke. Focus on the ball and dots. Light evenly and keep the dark mat free of white distractions. Use an even, level lane with a soft stop beyond the measured area. This setup is for putting only.

## First putt

1. Lay out the eight marks. Use a straightedge or taut line to establish the target. The coordinates are in rollbench/vision.py (`MARKS`). Put mark 7 at the starting ball center. With the ball removed, enter height and marker dimensions, select **Align 8 points**, click in numbered order and press **Apply**. The camera can be rotated. Left and right always refer to looking toward the target.
2. Aim for a check error of 2 mm or less. A 5 mm error is the software limit. Recheck if the camera, mat, lens rings or video mode change. The last live geometry is saved as alignment.json, without a face zero. Restore only with an unchanged setup. The visual readout shows the largest of the two held-out point errors.
3. Start without markers. Put a white ball near the origin. Look for a yellow cross and **Ready** after at least 0.35 s. Adjust threshold to separate the white ball from its surroundings. Stroke through mark 8 and inspect the trace. A dark club head reduces merging with the ball. An invalid track is rejected. A desk lamp changing brightness can cause false detections.
4. Mount two 12 mm white dots on matte dark backing, preferably 80–100 mm apart. The line between their centers should be parallel to the face at the same height above the mat. Keep both visible, symmetrically placed about the intended strike location and within about 45 mm behind the face if possible. Enter actual dimensions before aligning. A cyan line joins the detected centers. Calibrate against a machinist's square and press **Set face zero**. Verify the live readout at known angles. Re-zero after moving the markers or changing alignment.
5. Set up one short series at one target speed. Check direction bias and dispersion separately. Click **Latest putt** to leave a selected historical row. Export CSV and Full JSON before closing the console. Shots remain in memory while the process runs. The capture file name, camera settings, alignment parameters and time histories are included in JSON. No camera video is recorded or uploaded.

## GSPro practice green

1. Run the app on the GSPro Windows PC. Choose OpenAPI / Open Connect in GSPro. Leave its connector open and disconnect other launch-monitor clients. RollBench is a standalone putting client. There is no full-swing bridge.
2. Use a calibrated live source. Click **Connect** and select the putter in GSPro. Toggle to a different club and back if necessary. A player message with PT or PUTTER is required. Practice first, with automatic putting disabled as appropriate.
3. Review a slow straight putt. Click **Send last live putt** within 60 s. Check the resulting roll. Test one deliberate right and one left. If the local angles are correct and GSPro is reversed, use **Reverse HLA sign for GSPro**. That control affects only transmission. GSPro chooses the simulated green response.
4. **Arm next putt** sends only the next accepted live shot, with a 60 s timeout. It cancels on a lost connection or club change. Verify that the green is ready before arming. Shots are never replayed automatically after a timeout or failure. A 200 packet acknowledges JSON and lacks an explicit shot correlation in the published protocol. Always check the screen.
5. Speed and horizontal launch angle are the only measured ball fields sent. VLA, total spin and spin axis are zero assumptions. ContainsClubData is false. No sensor reports spin. The local TCP destination is fixed to 127.0.0.1 port 921. The web server also binds only to loopback on a separate, randomly assigned port. Do not forward either port. Close the console to stop the app and camera.

## Analyze clips

Place your own constant-rate, uncut, fixed-view clips in videos. Choose **Video file**, refresh and open a clip. The first frame waits for registration. Calibration marks must be visible then, or use an unchanged saved alignment with identical resolution. Enter physical capture fps if the stored playback rate differs. Keep at least 0.5 s of stationary ball before the stroke. File timing assumes no inserted or deleted frames. A clip cannot establish the live square-face reference in v0.1, so absolute face and face-to-path stay blank. It can still report the dot midpoint path and timing. File analysis does not initiate GSPro transmission.

## Engineering and validation

See **docs/Measurement.md**. From the extracted directory, after the first run, these PowerShell commands check the software and compare real data. Replace the sample path with your local export.

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe check_camera.py --index 0 --mode 720p200 --fmt MJPG
.\.venv\Scripts\python.exe validate.py .\rollbench.json
# Fill measured references in the generated CSV, then score it.
.\.venv\Scripts\python.exe validate.py .\rollbench.checks.csv
~~~

The checker skips demo shots. Supply independent known direction in degrees, known dynamic face angle in degrees only if independently available, and/or gate interval in milliseconds. Keep empty cells empty. Group trials by target and speed when interpreting bias. The checker will not overwrite an existing checks CSV. Static face checks are separate and use the live readout.

For manual installation or non-Windows offline review with Python 3.11–3.12, create a venv, install requirements.txt and run python app.py. The non-Windows camera backend uses OpenCV defaults. Command-line options include --no-browser and --port. Run python make_review.py to regenerate the standalone viewer. The desktop workflow was exercised on Linux with browser automation, a generated MJPEG clip and a test TCP receiver. Windows camera controls, any particular ELP unit and real GSPro behavior require hardware validation.

## Open development

The original code is under the MIT license. No proprietary SAM, ELP or GSPro software, course data or media are included. Python, NumPy, OpenCV, camera drivers and GSPro are separate dependencies with their own terms. Keep personal calibration, session exports and raw videos out of commits. Contributions of anonymized ground-truth trials with lighting, frame rate, lens settings, measured errors and missed strokes would be especially useful.

Prior art and references

- [Official Open Connect v1 protocol](https://gsprogolf.com/GSProConnectV1.html)
- [GSPro DIY integration information](https://gsprogolf.com/)
- [Community ball-only webcam approach](https://github.com/alleexx/cam-putting-py)
- [Direct webcam-to-GSPro project](https://github.com/CoderCommander/webcamPutting)
- [Science & Motion measurement concept](https://www.scienceandmotion.com/download/science/ARGC07_SAM_PuttLab_Concept_and_Tour_Data_2007.pdf)
- [Camera model B0H2TT4TGL](https://www.amazon.com/dp/B0H2TT4TGL) and [mode listing](https://manuals.plus/asin/B0H2TT4TGL)
- [Windows exposure property](https://learn.microsoft.com/en-us/windows-hardware/drivers/stream/ksproperty-cameracontrol-exposure)

