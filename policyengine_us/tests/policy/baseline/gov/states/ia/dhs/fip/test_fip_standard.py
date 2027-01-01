"""A reform can leave a family size out of the schedule."""

from types import SimpleNamespace

import numpy as np

from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import fip_standard


class Amounts:
    """The amounts for two and three people. There is none for one person."""

    def __getitem__(self, sizes):
        return np.array([{2: 361.0, 3: 426.0}[size] for size in np.asarray(sizes)])


def test_only_sizes_that_occur_are_looked_up():
    schedule = SimpleNamespace(main=Amounts(), additional=87)
    sizes = np.array([3, 2, 5, 2])
    assert fip_standard(sizes, 3, schedule).tolist() == [426, 361, 600, 361]
