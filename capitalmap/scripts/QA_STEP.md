# QA step for the preview workflow

Do not add this to `.github/workflows/capmap-preview.yml` on this branch. A separate cleanup PR is rewriting that workflow's triggers. Editing the file here would conflict with that PR, and opening a pull request that touches the workflow would start a paid preview.

When that cleanup has landed, add this step after the render:

```yaml
      - name: Loudness and freeze check
        run: |
          python3 capitalmap/scripts/qa_check.py "$VIDEO"
```

`qa_check.py` fails if integrated loudness is quieter than -16 LUFS, or if `freezedetect=n=0.003:d=1.5` reports any freeze longer than 3 seconds. `qa_analyze.sh` writes the contact sheet and the stats line next to a video and is the local version of the same check.
