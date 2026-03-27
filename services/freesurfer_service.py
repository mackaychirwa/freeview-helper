from __future__ import annotations

import os
import shutil
import re
from pathlib import Path

from core.command_runner import CommandRunner
from core.logger import Logger


class FreeSurferService:
    """
    Encapsulates FreeSurfer-specific processing (import and recon-all),
    independent from the GUI.
    """

    def __init__(self, runner: CommandRunner, logger: Logger) -> None:
        self._runner = runner
        self._logger = logger

    def _sanitize_subject_id(self, subject_id: str) -> str:
        """
        Make subject_id safe for FreeSurfer / shell usage.
        Example:
            T1_(mirage)_sd -> T1_mirage_sd
        """
        subject_id = re.sub(r"[^a-zA-Z0-9_-]", "_", subject_id)
        subject_id = re.sub(r"_+", "_", subject_id)
        return subject_id.strip("_")

    def import_nifti(
        self,
        subject_folder: Path,
        subjects_dir: Path,
        subject_id: str,
        nifti_file: Path,
    ) -> None:
        """
        Step 2: Import a NIfTI volume into FreeSurfer without running -all.
        """
        if not subject_folder.is_dir():
            self._logger.log("Error: Subject folder does not exist.")
            return
        if not subjects_dir.is_dir():
            self._logger.log("Error: Output folder (SUBJECTS_DIR) does not exist.")
            return
        if not subject_id:
            self._logger.log("Error: Subject ID is required.")
            return
        if not nifti_file.is_file():
            self._logger.log("Error: Selected NIfTI file does not exist.")
            return
        if not (
            str(nifti_file).lower().endswith(".nii")
            or str(nifti_file).lower().endswith(".nii.gz")
        ):
            self._logger.log("Error: Selected file is not a NIfTI (.nii or .nii.gz).")
            return

        if not shutil.which("recon-all"):
            self._logger.log(
                "Error: FreeSurfer recon-all not found on PATH. Please install FreeSurfer and configure your environment."
            )
            return

        # sanitize subject id
        subject_id = self._sanitize_subject_id(subject_id)

        cmd = ["recon-all", "-i", str(nifti_file), "-s", subject_id]
        env = os.environ.copy()
        env["SUBJECTS_DIR"] = str(subjects_dir)

        self._runner.run_command(
            cmd,
            env=env,
            working_dir=str(subject_folder),
            friendly_name=f"FreeSurfer import (Step 2) for subject {subject_id}",
        )

    def run_full(
        self,
        subjects_dir: Path,
        subject_id: str,
        skip_if_processed: bool,
        parallel: bool,
        openmp_threads: int,
    ) -> None:
        """
        Step 3: Run full recon-all (-all), optionally with parallel/OpenMP flags.
        """
        if not subjects_dir.is_dir():
            self._logger.log("Error: Output folder (SUBJECTS_DIR) does not exist.")
            return
        if not subject_id:
            self._logger.log("Error: Subject ID is required.")
            return

        # sanitize subject id
        subject_id = self._sanitize_subject_id(subject_id)

        subject_dir = subjects_dir / subject_id
        if subject_dir.exists() and skip_if_processed:
            self._logger.log(
                "Subject already processed. Skipping recon-all because 'skip if processed' is enabled."
            )
            return

        if not shutil.which("recon-all"):
            self._logger.log(
                "Error: FreeSurfer recon-all not found on PATH. Please install FreeSurfer and configure your environment."
            )
            return

        cmd = ["recon-all", "-s", subject_id, "-all"]
        if parallel:
            cmd.extend(["-parallel", "-openmp", str(max(1, openmp_threads))])

        env = os.environ.copy()
        env["SUBJECTS_DIR"] = str(subjects_dir)

        self._runner.run_command(
            cmd,
            env=env,
            working_dir=str(subjects_dir),
            friendly_name=f"FreeSurfer full recon-all (Step 3) for subject {subject_id}",
        )

    def resume(
        self,
        subjects_dir: Path,
        subject_id: str,
        parallel: bool,
        openmp_threads: int,
    ) -> None:
        """
        Resume Step 3: continue recon-all for an existing subject.
        """
        if not subjects_dir.is_dir():
            self._logger.log("Error: Output folder (SUBJECTS_DIR) does not exist.")
            return
        if not subject_id:
            self._logger.log("Error: Subject ID is required.")
            return

        # sanitize subject id
        subject_id = self._sanitize_subject_id(subject_id)

        subject_dir = subjects_dir / subject_id
        if not subject_dir.exists():
            self._logger.log(
                "Subject folder does not exist in SUBJECTS_DIR. Nothing to resume."
            )
            return

        if not shutil.which("recon-all"):
            self._logger.log(
                "Error: FreeSurfer recon-all not found on PATH. Please install FreeSurfer and configure your environment."
            )
            return

        cmd = ["recon-all", "-s", subject_id, "-all"]
        if parallel:
            cmd.extend(["-parallel", "-openmp", str(max(1, openmp_threads))])

        env = os.environ.copy()
        env["SUBJECTS_DIR"] = str(subjects_dir)

        self._runner.run_command(
            cmd,
            env=env,
            working_dir=str(subjects_dir),
            friendly_name=f"Resume FreeSurfer recon-all (Step 3) for subject {subject_id}",
        )

    def _find_nifti_file(self, root_folder: Path) -> Path | None:
        for dirpath, _, filenames in os.walk(root_folder):
            for name in filenames:
                lower = name.lower()
                if lower.endswith(".nii") or lower.endswith(".nii.gz"):
                    return Path(dirpath) / name
        return None