# FreeSurfer Helper – Cross-check

## Checklist

### Missing processing steps (DICOM → NIfTI → FreeSurfer)

| Step | Status | Notes |
|------|--------|--------|
| DICOM → NIfTI | Done | Step 1: `dcm2niix -z y -o <nifti_dir> <dicom_dir>`; finds first folder with `.dcm` files. |
| Import NIfTI into FreeSurfer | Done | Step 2: `recon-all -i <nifti_file> -s <subject_id>`; user picks exact NIfTI in file dialog. |
| Full recon-all | Done | Step 3: `recon-all -s <subject_id> -all` (optional `-parallel -openmp N`). |

Pipeline order is clear in the UI; user can run steps in sequence. Only one command runs at a time (buttons disabled), so steps are not interleaved.

---

### Correct recon-all usage

| Requirement | Status | Notes |
|-------------|--------|--------|
| Import with `-i` | Done | Step 2 uses `recon-all -i <file> -s <subject>`. |
| Full run with `-all` | Done | Step 3 uses `recon-all -s <subject> -all`. |
| Resume (no `-i`) | Done | Resume button uses `recon-all -s <subject> -all` only. |
| SUBJECTS_DIR | Done | Set in `env` for every recon-all call; output folder = SUBJECTS_DIR. |
| Working directory | Done | Step 2: subject folder; Step 3 / Resume: SUBJECTS_DIR. |

---

### Handling multiple subjects

| Aspect | Status | Notes |
|--------|--------|--------|
| Multiple subjects | Partial | One subject per “session”: user changes Subject ID and (if needed) Subject Folder / NIfTI, then runs steps again. Same SUBJECTS_DIR can hold many subjects. |
| Batch / queue | No | No list of subjects or batch run; each subject is configured and run manually. |

So: FS3 today, FS4 tomorrow works by changing Subject ID (and paths if data lives in different folders).

---

### Handling existing subjects (skip / resume)

| Feature | Status | Notes |
|---------|--------|--------|
| Skip if already processed | Done | “Skip Step 3 if subject already processed” checkbox; when on, Step 3 no-ops if `SUBJECTS_DIR/<subject_id>` exists. |
| Resume Step 3 | Done | “Resume Step 3” runs `recon-all -s <subject> -all`; safe to use after crash or interrupt. |
| Detect existing subject | Done | When output folder + subject ID are set, status/log can show “Subject already processed. You may run Step 3 or choose to skip.” |

---

### FreeSurfer environment setup

| Item | Status | Notes |
|------|--------|--------|
| SUBJECTS_DIR | Done | Set from “Output Folder” for all recon-all calls. |
| Output folder creation | Done | If user selects a non-existent path as output folder, app offers to create it (`mkdir -p`). |
| FREESURFER_HOME | Not set by app | User must have FreeSurfer installed and environment set up (e.g. `source SetUpFreeSurfer.sh`) before starting the app so `recon-all` is on PATH. |

---

### Error handling

| Error | Status | Notes |
|-------|--------|--------|
| Missing subject folder | Done | Log: “Please select a subject folder.” / “Subject folder does not exist.” |
| Missing SUBJECTS_DIR | Done | Log: “Please select an output folder” / “SUBJECTS_DIR does not exist.” |
| Missing subject ID | Done | Log: “Subject ID is required.” |
| No DICOMs in folder | Done | Step 1: “Could not find any DICOM files (*.dcm) under the subject folder.” |
| dcm2niix not found | Done | Step 1 + “Check my setup”: clear message. |
| recon-all not found | Done | Step 2/3/Resume + “Check my setup”: clear message. |
| NIfTI file missing/wrong | Done | Step 2: “Selected NIfTI file does not exist” / “Selected file is not a NIfTI (.nii or .nii.gz).” |
| Resume with no subject | Done | “Subject folder does not exist in SUBJECTS_DIR. Nothing to resume.” |
| Command exits with error | Done | CommandRunner logs exit code and “failed with exit code X.” |
| Second command while one running | Done | “Another command is already running. Please wait.” |

---

### Run FS3 today, FS4 tomorrow

| Concern | Status | Notes |
|---------|--------|--------|
| Different subject IDs | Supported | User enters a new Subject ID for each subject. |
| Same SUBJECTS_DIR | Supported | One output folder; each subject is `SUBJECTS_DIR/<subject_id>`. |
| No global “lock” | Safe | No stored state that would block running another subject later. |

So users can run one subject (e.g. FS3) today and another (e.g. FS4) tomorrow with no change to app logic.

---

### Preventing common FreeSurfer mistakes

| Mistake | Status | Notes |
|---------|--------|--------|
| Wrong SUBJECTS_DIR | Mitigated | User picks output folder; app sets it for every call. |
| Forgetting `-all` | N/A | Step 3 always uses `-all`. |
| Running two recon-alls at once | Prevented | Only one command at a time; buttons disabled. |
| Overwriting subject | Mitigated | “Skip if subject already processed” avoids re-running Step 3; user can still overwrite by unchecking and running again. |
| Wrong NIfTI (e.g. T2) | Partial | User chooses file in Step 2; no automatic T1 vs T2 detection. |

---

### Pipeline robustness (could anything break it?)

| Risk | Status | Notes |
|------|--------|--------|
| Running Step 3 before Step 2 | Low | recon-all -s X -all will create or continue; if subject not imported, FreeSurfer may error (handled as command failure in log). |
| Crash during recon-all | Handled | User can use “Resume Step 3” to continue. |
| Invalid paths / missing tools | Handled | Validations and setup check; errors shown in log. |

---

## Improvement ideas (current vs possible)

| Idea | Current | Possible change |
|------|---------|------------------|
| Auto-detecting T1 scans | No; user picks NIfTI in Step 2. | Optional: scan DICOM/NIfTI metadata or filenames and suggest/prefer T1 (e.g. “T1_MPRAGE”); still allow manual override. |
| Resume if recon-all crashed | Yes. | “Resume Step 3” is exactly that; could add short help text: “Use this if recon-all stopped or crashed.” |
| Automatic subject naming | No; user types Subject ID. | Optional: suggest name from folder or NIfTI filename (e.g. `subject_001` or scan ID); user can edit. |
| Progress monitoring | Indeterminate bar + full log. | Optional: parse recon-all stdout for “step X/35” and show determinate progress or step label. |
| Safe CPU usage | Parallel off by default; OpenMP default 1; max 64 in spinbox. | Optional: cap OpenMP at `os.cpu_count()` and show “e.g. 4 cores” hint. |

---

## Summary

- **Processing steps**: DICOM → NIfTI → Import → Full recon-all are all present and used correctly.
- **recon-all**: `-i` for import, `-s <subject> -all` for full/resume, SUBJECTS_DIR and working dir set.
- **Multiple subjects**: Supported by changing Subject ID (and paths) between runs; no batch UI.
- **Existing subjects**: Skip option and “Resume Step 3” are implemented; existing subject is detected and messaged.
- **Environment**: SUBJECTS_DIR and output folder creation are handled; FreeSurfer itself must be installed and set up by the user.
- **Errors**: Missing folders, wrong file type, missing tools, and command failures are reported in the log.
- **FS3 today, FS4 tomorrow**: Works with different subject IDs and the same output folder.
- **Mistakes**: Single-command-at-a-time and SUBJECTS_DIR handling reduce common errors; T1 vs T2 is not auto-detected.
- **Pipeline**: Resume after crash is supported; no major pipeline-breaking gaps identified.

Improvements listed above (T1 hint, resume hint, optional auto-naming, progress parsing, CPU cap) are optional enhancements, not required for correct or safe use.
