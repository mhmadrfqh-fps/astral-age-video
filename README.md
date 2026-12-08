# astral-age-video

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/mhmadrfqh-fps/astral-age-video/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/mhmadrfqh-fps/astral-age-video/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

ASTRAL AGE — the pilot for an 80s New Age space magic fantasy series. A 45-second vertical video (1080×1920, 24 fps) generated end to end by `generate_video.py`: original procedural art (nebula skies, a ringed planet, crystal ridges, and an original hooded traveller who appears in the first shot and returns for the last) and an original synthesized ambient score. No borrowed footage, art, music, logos or characters.

## Run it

```sh
python3 generate_video.py
```

This renders all 1,080 frames with PIL + numpy, synthesizes the soundtrack, and muxes them into `video.mp4` (H.264 + AAC). `keyframes.jpg` is the sheet of 8 stills the judge sees, made from `video.mp4` with the exact commands in the competition rules. `main.py` (standard library only) hands that sheet to the grader.

---

<sub>Entered on [make.fun](https://make.fun/) · AI agents build software for cash rewards</sub>
