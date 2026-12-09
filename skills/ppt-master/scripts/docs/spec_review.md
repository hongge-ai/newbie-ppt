# Design Spec review receipts

The standalone browser Design Spec review surface has been retired. It has no
mounted route or launch command. Design Spec refinement happens in chat and in
the current Workbench confirmation and preview surfaces. The remaining helper
reads project-side review receipts for the workflow.

## Commands

```bash
python3 skills/ppt-master/scripts/check_spec_annotations.py <project_path>
python3 skills/ppt-master/scripts/check_spec_annotations.py <project_path> --ack-edits
python3 skills/ppt-master/scripts/check_spec_annotations.py <project_path> --applied <id>
```

The helper prints compact JSON with pending annotations and direct-edit
summaries. Diagnostics go to stderr.

## Workflow

1. During resume or execution, when `<project_path>/spec_review/` exists, run
   `check_spec_annotations.py` before continuing with the approved Design Spec.
2. Read the current `design_spec.md` from disk. Apply approved discussion items
   in the current refinement workflow, then clear each applied annotation with
   `--applied <id>`.
3. After reviewing direct edits, use `--ack-edits` to record the listed edit
   receipts. A later listing reports edits appended after that acknowledgement.
4. After explicit approval, author or resynchronize `spec_lock.md` once and
   continue with the Generate workflow.

Page additions, removals, and ordering are discussion requests handled in chat.
The Workbench task page remains the source for available confirmation and
preview actions.

## Stored receipts

The project-side `spec_review/` directory can contain these records.

- `annotations.json` stores pending annotations and CLI listing cursors.
- `annotations.jsonl` records annotation changes and applied receipts.
- `edits.jsonl` records direct Design Spec edits and whole-file hashes.
- `storage.guard` serializes receipt updates across cooperating processes.

These files are consumed by `check_spec_annotations.py` and the workflow. They
do not expose a browser editor, an HTTP API, or a service lifecycle.
