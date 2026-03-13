from __future__ import annotations

import os
import shutil
from pathlib import Path

from core.command_runner import CommandRunner
from core.logger import Logger


class DicomConversionService:
    """
    Responsible for locating DICOM data and invoking the DICOM-to-NIfTI
    conversion command. Does not know about GUI details.
    """

    def __init__(self, runner: CommandRunner, logger: Logger) -> None:
        self._runner = runner
        self._logger = logger

    def convert_subject_folder(self, subject_folder: Path) -> None:
        if not subject_folder.is_dir():
            self._logger.log("Error: Subject folder does not exist.")
            return

        # dicom_dir = self._find_dicom_folder(subject_folder)
        # if dicom_dir is None:
        #     self._logger.log(
        #         "Error: Could not find any DICOM files (*.dcm) under the subject folder."
        #     )
        #     return
        dicom_dir = subject_folder
        
        nifti_out_dir = subject_folder / "nifti"
        nifti_out_dir.mkdir(exist_ok=True)

        if not shutil.which("dcm2niix"):
            self._logger.log(
                "Error: dcm2niix not found on PATH. Please install dcm2niix on this system."
            )
            return

        cmd = [
            "dcm2niix",
            "-z",
            "y",
            "-o",
            str(nifti_out_dir),
            str(dicom_dir),
        ]

        env = os.environ.copy()
        self._runner.run_command(
            cmd,
            env=env,
            working_dir=str(subject_folder),
            friendly_name="DICOM to NIfTI conversion",
        )

    def _find_dicom_folder(self, root_folder: Path) -> Path | None:
        # for dirpath, _, filenames in os.walk(root_folder):
        #     if any(name.lower().endswith(".dcm") for name in filenames):
        #         return Path(dirpath)
        return root_folder


