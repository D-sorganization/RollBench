# Measurement model and limits

## Geometry

Use x down the target line and y positive to the right while looking down that line. Angles in degrees are positive right. The camera may be rotated. Physical left and right are set by the order of the four corner clicks. Record heights from the mat, not from the subfloor.

The eight reference points are given in mm.

| Mark | x | y | Purpose |
|---|---:|---:|---|
| 1 | −300 | −200 | Rear left |
| 2 | 600 | −200 | Target left |
| 3 | 600 | 200 | Target right |
| 4 | −300 | 200 | Rear right |
| 5 | 150 | −200 | Left edge midpoint |
| 6 | 150 | 200 | Right edge midpoint |
| 7 | 0 | 0 | Independent origin check |
| 8 | 400 | 0 | Independent line check |

A one-parameter radial division model corrects the measured pixel offset d from the image center to d/(1+k r²), where r is the radius normalized by half the longer frame dimension. The four corners define the mat homography after correction. Search k from −0.32 to +0.32 by 0.002, minimizing the maximum midpoint error plus 2|k| mm. The two checks remain outside the fit. This simple approximation cannot handle every lens, a tilted field, a shifted crop center or a nonflat mat. Avoid an extreme wide-angle setting. Use the central image area.

Let m be a point projected onto the mat and c the intersection of the center pixel ray with that plane. For a near-vertical lens at height H and an object moving on a parallel plane at h, the estimated coordinate is c + (1−h/H)(m−c). The center ray approximates the vertical plumb foot. Assume ball radius 21.335 mm and measure the marker plane separately. At H = 1,950 mm, neglecting ball height would inflate the nominal scale by around 1.1%. Parallax from putter lift or a tilted camera remains. A spherical silhouette center is only an approximation to the true projected center.

## Detect and measure

OpenCV thresholds grayscale frames and filters external contours by size, fill and aspect. Local projection area gives approximate diameter in mm. The ball window is 30–54 mm. Dots are 7–20 mm with separation within 11% of the declared value. Dark separation between objects is essential. Multiple viable bright objects in the ball corridor can reject a shot. A compact specular reflection or a hand can still fool the detector.

- A single ball must rest near the origin for 0.35 s and remain within about 3 mm before lock. Motion starts after 6 mm forward travel. Tracking normally ends at the first sample beyond 390 mm. A time limit or lost ball can shorten the interval. At least five moving frames and 160 mm of span are required.
- Least-squares y = m x + b relative to address gives horizontal angle atan(m). Limits include 7 mm absolute intercept, 3 mm transverse RMS, 18° absolute direction, positive travel, at most 83 ms between samples, 0.25–6.5 m/s and an along-track RMS limit of the larger of 5 mm and 2.5% of the span. Thresholds are provisional engineering choices.
- Project the samples on the fitted direction and regress distance against time. The slope is initial-window speed, not instantaneous launch velocity. A slowing ball can bias the result low relative to launch. Convert by dividing m/s by 0.44704 to get mph. The 10 ft projection is 120 tan(angle) in inches. It ignores break and speed. A 1° error is about 2.09 inches at 10 ft.
- Fit the first 70 ms of moving data, with at least four points, to estimate when the ball left the origin. Treat this as a time reference. The putter head and ball may overlap near contact and delivery timestamps can jitter. The recorded gap to the last usable pre-contact head frame is important.
- Sort the dots by y. With separation vector (dx, dy) from left to right, the horizontal face-normal proxy is atan2(−dx,dy) minus the zero obtained against a square. Dot midpoint velocity is estimated by linear regression over the last 65 ms before the estimated contact. Path is atan2(vy,vx). The linearly extrapolated face at that instant and the window-averaged path can differ from true contact values, especially with rapid rotation. Face minus path uses these two estimates. A changing lie or loft can affect projection.
- A continuous marker history locates a settled address, the first 4 mm backswing crossing, the minimum x position and the estimated ball start. Tempo is backswing time divided by time from reversal to start. Address angle is a median taken from a short stable period. A missing baseline, incomplete backswing, occlusion or small stroke may leave these fields blank.
- Fit residuals describe scatter against a model, not absolute uncertainty. If transverse dot localization SD is σ pixels and the baseline is B pixels, small-angle face SD is approximately √2 σ/B radians for independent equal errors. This is conditional on a perfect zero and geometry. Do not interpret the number of displayed decimal places as accuracy.

## Data contract

CSV uses one row per accepted trial. JSON adds the raw time series of detected coordinates, including marker yaw before zero correction. No images are included. Each capture mode has its own label. Session averages pool shots from the selected source type, so restart the app for a clean comparison after moving hardware.

| Field | Meaning |
|---|---|
| idx, id, date | Trial order, local unique ID in JSON, UTC recording time |
| mps, mph, hla | Initial-window speed and start direction in degrees |
| gates_mps | Interpolated axial speed between x = 80 and x = 320 mm, when both are bracketed |
| offset_10ft | Direction-only projected offset in inches |
| face, address, path, face_path | Estimated projected angles in degrees, positive right |
| head_mps, back_mm | Pre-contact dot midpoint speed and axial backswing length |
| back_ms, forward_ms, tempo | Timing and dimensionless ratio |
| frames, fps, span_mm | Count, effective sample frequency and x-span of moving measurements |
| line_rms, speed_rms | Cross-line y residual and along-line distance residual in mm |
| first_mm, last_mm, gap_ms | First and final forward displacement from address, and marker gap to contact |
| check_mm, zero, queue_drops | Maximum held-out position error, square reading in degrees, cumulative queue discards for that capture |
| ball | Array of [time_ms, x_mm, y_mm] |
| club | Array of [time_ms, x_mm, y_mm, raw_yaw_deg] |
| origin | Median stationary ball coordinates in mm |
| calibration, settings, capture | Geometry, requested source parameters and driver or clip summary |

## Validation and evolution

Use page 4 of the guide. Host monotonic timestamps are taken after camera delivery, not at sensor exposure. The camera diagnostic reports arrival cadence and exact repeated subsamples. It cannot detect every skipped or duplicated exposure. A driver may buffer frames even with zero application queue drops. Check timing against an independent source. A 2 m/s ball covers the 240 mm gate span in 120 ms. A 1 ms net timing error contributes about 0.83% speed error. A second camera can check this only when its true frame rate and timing are known.

Keep the mat direction fixture independent of the registration marks. Repeat tests at different positions and after reinstallation. Use the same known speed or angle within each comparison group. Record missed detections and false shots separately because the export contains only accepted strokes. Never use the face of a freely moving hand-held putter as direction ground truth. Static marker placement validates the stationary measurement only. A dynamic reference requires a constrained carriage or independent synchronized instrument.

One view cannot infer how face, path, contact location and friction separately caused launch from ball direction alone. This version observes the markers directly. No face-angle weighting or spin estimate is assumed. For deeper analysis, validate face and path dynamically first. Add a synchronized side camera with a common calibration target and a rigid multi-marker head target for 3D pose. Add ball markings and verify rotation before reporting roll or skid. Use a calibrated putter geometry model before estimating impact location. Do not infer SAM-equivalent accuracy from the synthetic tests.

