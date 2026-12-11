"""New FIR intake (switch: new_fir). A guided flow from one uploaded FIR to a registered case and its life cycle.

Everything here is computed live by the existing extractor (src/extract) and the resolver's own name normalisation and scoring
(src/resolve); nothing is specific to the sample file. Cases registered here go to their OWN store, data/intake/ufir_intake.db
(git-ignored), with its own hash-chained audit log. The selected store and the synthetic case set are opened read-only.
No language model is used. The original file is not kept. The text read from it is saved in the New FIR store on this laptop so
the case page can show it, and is wiped by reset.

    python -m src.intake reset      empty the intake store (cases, drafts, the saved FIR text and its audit log)
    python -m src.intake status     where the store is, how many cases, the audit head, whether an OCR engine was found
"""
