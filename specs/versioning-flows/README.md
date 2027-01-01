# Versioning flows

The pictures of the worked release flows in
[versioning-standard.md](../versioning-standard.md#worked-flows): a happy
path, a store rejection, a fix that goes forward, a hotfix on a release
branch, and a release of an earlier candidate.

| File | What it is |
| --- | --- |
| `flows.json` | The scenarios: each flow's branches, commits, tags, what a build reads, what ran and which stage it reached |
| `generate.py` | Draws one SVG per flow from `flows.json`. Standard library only |
| `flow-1.svg` to `flow-5.svg` | The generated pictures. Don't edit them by hand |

To change a flow, edit `flows.json` and regenerate:

```bash
python3 specs/versioning-flows/generate.py
```

To confirm the committed pictures match the scenarios:

```bash
python3 specs/versioning-flows/generate.py --check
```

The scenario file is written to be read by more than the drawing script:
each cut in it names its inputs and the tag, version and build code that
should come out, which is what the release tooling's tests will assert.
