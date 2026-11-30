# Raw Capture Inventory & Instructions — Team Epic Stars (`TM-829CFFAF53A`)

This folder organizes the capture metadata log (`capture_log.csv`) built from the physical **Insta360 X3** 360° captures stored in the repository:

- **Living Room (7 stations, `5952 x 2976`):** `data/raw/living/pano/{centre,front_middle,front_left,front_right,back_middle,back_left,back_right}.jpg` + metric anchor `data/raw/living/scale_refs.yaml` (`2.070 m` main door height).
- **Kitchen (4 stations, `11968 x 5984` raw -> `5952 x 2976` normalized):** `New Images/IMG_7373.JPG.jpeg`–`IMG_7376.JPG.jpeg` -> `data/raw/kitchen/pano/{nook,cooktop,appliance,centre}.jpg`.
- **Bedroom Suite (6 stations, `11968 x 5984` raw -> `5952 x 2976` normalized):** `New Images/IMG_7377.JPG.jpeg`–`IMG_7382.JPG.jpeg` -> `data/raw/bedroom/pano/{portal,hallway,corridor,entry,centre,bed}.jpg`.

## Remaining Manual Step Before Competition Portal Submission
The competition checklist requires **unedited smartphone walkthrough videos** alongside `capture_log.csv` following the portal's sample `raw_capture` README:
1. Copy your unedited phone `.mp4` / `.mov` videos from the Living Room, Kitchen, and Bedroom walkthroughs into this folder (`Raw_Capture/`).
2. Add one row per phone video in `Raw_Capture/capture_log.csv` (matching the sample `raw_capture` README columns if your portal sample uses custom headers).
3. An automated AI agent cannot physically film phone videos, so no `.mp4`/`.mov` files were fabricated or synthesized here.
