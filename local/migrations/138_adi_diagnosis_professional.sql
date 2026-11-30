-- ADI Technical Intelligence 8.0: ficha profesional de cada propuesta. Aditiva; no modifica diagnósticos anteriores.
CREATE TABLE IF NOT EXISTS adi_lab_diagnosis_details (
 diagnosis_id INTEGER PRIMARY KEY REFERENCES adi_lab_diagnoses(id),
 symptoms TEXT NOT NULL,
 hypotheses TEXT NOT NULL,
 recommended_tests TEXT NOT NULL,
 expected_measurements TEXT NOT NULL DEFAULT '',
 evidence_json TEXT NOT NULL,
 confidence TEXT NOT NULL CHECK(confidence IN ('baja','media','alta')),
 confidence_reason TEXT NOT NULL,
 limitations TEXT NOT NULL,
 created_at TEXT NOT NULL
);
