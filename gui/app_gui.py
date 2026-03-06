from __future__ import annotations

import os
import queue
import shutil
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog
from tkinter.scrolledtext import ScrolledText

from core.logger import QueueLogger
from core.command_runner import CommandRunner
from services.dicom_conversion_service import DicomConversionService
from services.freesurfer_service import FreeSurferService


class FreeSurferApp:
    """
    Tkinter GUI application to help non-technical users run
    DICOM-to-NIfTI conversion and FreeSurfer recon-all commands.

    The screen is organised into clear steps that match a simple
    “Step 1 / Step 2 / Step 3” mental model.
    """

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("FreeSurfer Helper")
        self.root.minsize(900, 650)

        self.subject_folder_var = tk.StringVar()
        self.subject_id_var = tk.StringVar()
        self.subjects_dir_var = tk.StringVar()
        self.skip_if_processed_var = tk.BooleanVar(value=True)
        self.status_var = tk.StringVar(value="Ready.")
        self.parallel_var = tk.BooleanVar(value=False)
        # Default to 1 thread; cap at CPU count for safe parallel use
        _max_cpus = os.cpu_count()
        self._openmp_max = max(1, min(64, _max_cpus if _max_cpus is not None else 64))
        self.openmp_threads_var = tk.IntVar(value=1)

        self.log_queue: "queue.Queue[str]" = queue.Queue()
        self.logger = QueueLogger(self.log_queue)

        self._build_gui()

        self.command_runner = CommandRunner(
            logger=self.logger,
            on_start=self._on_command_start,
            on_complete=self._on_command_complete,
        )
        self.dicom_service = DicomConversionService(self.command_runner, self.logger)
        self.freesurfer_service = FreeSurferService(self.command_runner, self.logger)

        self._poll_log_queue()

    def _build_gui(self) -> None:
        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.grid(row=0, column=0, sticky="nsew")

        self.root.rowconfigure(0, weight=1)
        self.root.columnconfigure(0, weight=1)

        for i in range(4):
            main_frame.rowconfigure(i, weight=0)
        main_frame.rowconfigure(4, weight=1)
        main_frame.columnconfigure(1, weight=1)

        ttk.Label(main_frame, text="1. Subject Folder (DICOMs and data)").grid(
            row=0, column=0, columnspan=3, sticky="w"
        )
        ttk.Button(
            main_frame, text="Select Subject Folder", command=self._select_subject_folder
        ).grid(row=1, column=0, sticky="w")
        ttk.Entry(
            main_frame,
            textvariable=self.subject_folder_var,
            state="readonly",
            width=80,
        ).grid(row=1, column=1, columnspan=2, sticky="we", padx=(5, 0))

        ttk.Label(
            main_frame,
            text="2. Subject ID (for example: subject1 or patient_001)",
        ).grid(
            row=2, column=0, sticky="w", pady=(10, 0)
        )
        ttk.Entry(main_frame, textvariable=self.subject_id_var, width=30).grid(
            row=2, column=1, sticky="w", pady=(10, 0)
        )

        ttk.Label(main_frame, text="3. Output Folder (SUBJECTS_DIR)").grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(10, 0)
        )
        ttk.Button(
            main_frame, text="Select Output Folder", command=self._select_subjects_dir
        ).grid(row=4, column=0, sticky="w")
        ttk.Entry(
            main_frame,
            textvariable=self.subjects_dir_var,
            state="readonly",
            width=80,
        ).grid(row=4, column=1, columnspan=2, sticky="we", padx=(5, 0))

        controls_frame = ttk.LabelFrame(main_frame, text="Steps", padding=10)
        controls_frame.grid(row=5, column=0, columnspan=3, sticky="we", pady=(10, 0))
        for i in range(3):
            controls_frame.columnconfigure(i, weight=1)

        ttk.Label(
            controls_frame,
            text="Step 1: Convert DICOM to NIfTI (creates NIfTI files from your scan)",
        ).grid(row=0, column=0, columnspan=3, sticky="w")
        self.convert_button = ttk.Button(
            controls_frame,
            text="Run Step 1 (DICOM → NIfTI)",
            command=self._on_convert_dicom,
        )
        self.convert_button.grid(row=1, column=0, columnspan=3, sticky="we", padx=5, pady=2)

        ttk.Separator(controls_frame, orient="horizontal").grid(
            row=2, column=0, columnspan=3, sticky="we", pady=5
        )

        ttk.Label(
            controls_frame,
            text="Step 2: Import NIfTI into FreeSurfer (sets up the subject)",
        ).grid(row=3, column=0, columnspan=3, sticky="w")
        self.import_button = ttk.Button(
            controls_frame,
            text="Run Step 2 (Import NIfTI)",
            command=self._on_import_nifti,
        )
        self.import_button.grid(row=4, column=0, columnspan=3, sticky="we", padx=5, pady=2)

        ttk.Separator(controls_frame, orient="horizontal").grid(
            row=5, column=0, columnspan=3, sticky="we", pady=5
        )

        ttk.Label(
            controls_frame,
            text="Step 3: Run full recon-all (this can take many hours)",
        ).grid(row=6, column=0, columnspan=3, sticky="w")
        self.recon_button = ttk.Button(
            controls_frame,
            text="Run Step 3 (full recon-all)",
            command=self._on_run_recon_all,
        )
        self.recon_button.grid(row=7, column=0, sticky="we", padx=5, pady=2)

        self.resume_button = ttk.Button(
            controls_frame,
            text="Resume Step 3 (continue recon-all)",
            command=self._on_resume_recon_all,
        )
        self.resume_button.grid(row=7, column=1, sticky="we", padx=5, pady=2)

        ttk.Label(
            controls_frame,
            text="Use 'Resume Step 3' if recon-all stopped or crashed.",
            font=("", 9),
        ).grid(row=8, column=0, columnspan=3, sticky="w", padx=5, pady=(2, 0))

        ttk.Checkbutton(
            controls_frame,
            text="Skip Step 3 if subject already processed",
            variable=self.skip_if_processed_var,
        ).grid(row=9, column=0, columnspan=3, sticky="w", padx=5, pady=(5, 0))

        ttk.Button(
            controls_frame,
            text="Check my setup",
            command=self._on_check_setup,
        ).grid(row=7, column=2, sticky="we", padx=5, pady=2)

        advanced_frame = ttk.LabelFrame(main_frame, text="Advanced (optional)", padding=10)
        advanced_frame.grid(row=6, column=0, columnspan=3, sticky="we", pady=(10, 0))
        advanced_frame.columnconfigure(1, weight=1)

        ttk.Checkbutton(
            advanced_frame,
            text="Use parallel processing for Step 3 (advanced users)",
            variable=self.parallel_var,
        ).grid(row=0, column=0, columnspan=2, sticky="w")

        _cores_hint = f" (this PC has {self._openmp_max} cores)"
        ttk.Label(
            advanced_frame,
            text=f"Number of CPU threads (OpenMP){_cores_hint}:",
        ).grid(row=1, column=0, sticky="w", pady=(5, 0))
        self.openmp_spinbox = ttk.Spinbox(
            advanced_frame,
            from_=1,
            to=self._openmp_max,
            textvariable=self.openmp_threads_var,
            width=5,
        )
        self.openmp_spinbox.grid(row=1, column=1, sticky="w", padx=(5, 0), pady=(5, 0))

        ttk.Label(main_frame, text="Log (what the program is doing)").grid(
            row=7, column=0, columnspan=3, sticky="w", pady=(10, 0)
        )

        self.log_text = ScrolledText(main_frame, height=15, state="disabled")
        self.log_text.grid(row=8, column=0, columnspan=3, sticky="nsew")

        progress_frame = ttk.Frame(main_frame)
        progress_frame.grid(row=9, column=0, columnspan=3, sticky="we", pady=(5, 0))
        progress_frame.columnconfigure(0, weight=1)

        self.progress = ttk.Progressbar(
            progress_frame, mode="indeterminate", maximum=100
        )
        self.progress.grid(row=0, column=0, sticky="we")

        self.status_label = ttk.Label(progress_frame, textvariable=self.status_var)
        self.status_label.grid(row=1, column=0, sticky="w")

    def _select_subject_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select Subject Folder")
        if folder:
            self.subject_folder_var.set(folder)
            self.logger.log(f"Selected subject folder: {folder}")

    def _select_subjects_dir(self) -> None:
        folder = filedialog.askdirectory(title="Select FreeSurfer SUBJECTS_DIR")
        if folder:
            self.subjects_dir_var.set(folder)
            self.logger.log(f"Selected SUBJECTS_DIR: {folder}")
            self._ensure_subjects_dir_exists(Path(folder))
            self._check_existing_subject()

    def _ensure_subjects_dir_exists(self, subjects_dir: Path) -> None:
        if not subjects_dir.exists():
            try:
                subjects_dir.mkdir(parents=True, exist_ok=True)
                self.logger.log(f"Created output folder (SUBJECTS_DIR): {subjects_dir}")
            except OSError as exc:
                self.logger.log(f"Error: Could not create output folder: {exc}")
        else:
            self.logger.log(f"Using existing SUBJECTS_DIR: {subjects_dir}")

    def _on_convert_dicom(self) -> None:
        subject_folder_str = self.subject_folder_var.get().strip()
        if not subject_folder_str:
            self.logger.log("Error: Please select a subject folder.")
            return

        subject_folder = Path(subject_folder_str)
        self.dicom_service.convert_subject_folder(subject_folder)

    def _on_import_nifti(self) -> None:
        subject_folder_str = self.subject_folder_var.get().strip()
        subjects_dir_str = self.subjects_dir_var.get().strip()
        subject_id = self.subject_id_var.get().strip()

        if not subject_folder_str:
            self.logger.log("Error: Please select a subject folder.")
            return
        if not subjects_dir_str:
            self.logger.log("Error: Please select an output folder (SUBJECTS_DIR).")
            return

        subject_folder = Path(subject_folder_str)
        subjects_dir = Path(subjects_dir_str)

        nifti_path_str = filedialog.askopenfilename(
            title="Select NIfTI file for this subject",
            initialdir=str(subject_folder),
            filetypes=[
                ("NIfTI files", "*.nii *.nii.gz"),
                ("All files", "*.*"),
            ],
        )
        if not nifti_path_str:
            self.logger.log("Import cancelled: no NIfTI file was selected.")
            return

        nifti_path = Path(nifti_path_str)
        self.logger.log(f"Selected NIfTI file: {nifti_path}")

        self.freesurfer_service.import_nifti(
            subject_folder=subject_folder,
            subjects_dir=subjects_dir,
            subject_id=subject_id,
            nifti_file=nifti_path,
        )

    def _on_run_recon_all(self) -> None:
        subjects_dir_str = self.subjects_dir_var.get().strip()
        subject_id = self.subject_id_var.get().strip()

        if not subjects_dir_str:
            self.logger.log("Error: Please select an output folder (SUBJECTS_DIR).")
            return

        subjects_dir = Path(subjects_dir_str)
        openmp = self._clamp_openmp(self.openmp_threads_var.get())
        self.freesurfer_service.run_full(
            subjects_dir=subjects_dir,
            subject_id=subject_id,
            skip_if_processed=self.skip_if_processed_var.get(),
            parallel=self.parallel_var.get(),
            openmp_threads=openmp,
        )

    def _on_resume_recon_all(self) -> None:
        subjects_dir_str = self.subjects_dir_var.get().strip()
        subject_id = self.subject_id_var.get().strip()

        if not subjects_dir_str:
            self.logger.log("Error: Please select an output folder (SUBJECTS_DIR).")
            return

        subjects_dir = Path(subjects_dir_str)
        openmp = self._clamp_openmp(self.openmp_threads_var.get())
        self.freesurfer_service.resume(
            subjects_dir=subjects_dir,
            subject_id=subject_id,
            parallel=self.parallel_var.get(),
            openmp_threads=openmp,
        )

    def _clamp_openmp(self, value: int) -> int:
        """Clamp OpenMP threads to 1.._openmp_max for safe CPU usage."""
        try:
            n = int(value)
        except (TypeError, ValueError):
            n = 1
        return max(1, min(n, self._openmp_max))

    def _on_check_setup(self) -> None:
        """
        Give the user a simple, friendly summary of whether the tools
        and folders appear ready.
        """
        self.logger.log("Checking your setup...")

        if shutil.which("dcm2niix"):
            self.logger.log("✓ DICOM converter (dcm2niix) is installed.")
        else:
            self.logger.log(
                "✗ DICOM converter (dcm2niix) is NOT found. Please install it or ask your IT support."
            )

        if shutil.which("recon-all"):
            self.logger.log("✓ FreeSurfer recon-all is installed and on your PATH.")
        else:
            self.logger.log(
                "✗ FreeSurfer recon-all is NOT found. Please make sure FreeSurfer is installed and your FreeSurfer setup script has been run."
            )

        subjects_dir_str = self.subjects_dir_var.get().strip()
        if subjects_dir_str:
            subjects_dir = Path(subjects_dir_str)
            if subjects_dir.is_dir():
                self.logger.log(f"✓ SUBJECTS_DIR exists: {subjects_dir}")
            else:
                self.logger.log(
                    f"✗ SUBJECTS_DIR does not exist yet: {subjects_dir}. It will be created when you select it."
                )
        else:
            self.logger.log("ℹ No SUBJECTS_DIR selected yet.")

        self.logger.log("Setup check finished.")

    def _check_existing_subject(self) -> None:
        subjects_dir_str = self.subjects_dir_var.get().strip()
        subject_id = self.subject_id_var.get().strip()
        if not subjects_dir_str or not subject_id:
            self.status_var.set("Ready.")
            return
        subject_dir = Path(subjects_dir_str) / subject_id
        if subject_dir.exists():
            msg = "Subject already processed. You may run Step 3 or choose to skip."
            self.logger.log(msg)
            self.status_var.set(msg)
        else:
            self.status_var.set("Ready.")

    def _on_command_start(self) -> None:
        self._set_buttons_state("disabled")
        self.progress.start(10)
        self.status_var.set("Processing... This may take a while.")

    def _on_command_complete(self) -> None:
        self.progress.stop()
        self._set_buttons_state("normal")
        self.status_var.set("Ready.")

    def _set_buttons_state(self, state: str) -> None:
        self.convert_button.config(state=state)
        self.import_button.config(state=state)
        self.recon_button.config(state=state)
        self.resume_button.config(state=state)

    def _poll_log_queue(self) -> None:
        try:
            while True:
                msg = self.log_queue.get_nowait()
                self._append_log(msg)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_log_queue)

    def _append_log(self, message: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")


def run_app() -> None:
    root = tk.Tk()
    FreeSurferApp(root)
    root.mainloop()


