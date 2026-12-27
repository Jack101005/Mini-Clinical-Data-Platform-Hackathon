import datetime as dt

import pytest

from clinical import pipeline, sample

TODAY = dt.date(2026, 12, 27)


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("built")
    data = sample.generate(root / "data", n_patients=600, seed=21)
    summary = pipeline.run(data, root / "out", root / "secret.key", today=TODAY, quiet=True)
    return {"root": root, "data": data, "out": root / "out", "summary": summary}
