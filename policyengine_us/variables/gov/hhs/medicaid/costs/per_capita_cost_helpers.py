"""Full-benefit spending per full-year equivalent enrollee (MACStats Exhibit 22)."""

import numpy as np


class MedicaidPerEnrolleeCosts:
    """Use the state's total spending ratio for missing group prices."""

    def __init__(self, p, state_code):
        state_total = p.total[state_code]
        national_total = p.national.total
        self.state_ratio = np.divide(
            state_total,
            national_total,
            out=np.ones_like(state_total, dtype=float),
            where=national_total > 0,
        )

        def state_or_scaled_national(state_param, national_value):
            state_val = state_param[state_code]
            return np.where(state_val > 0, state_val, national_value * self.state_ratio)

        self.child = state_or_scaled_national(p.child, p.national.child)
        self.other_adult = state_or_scaled_national(
            p.other_adult, p.national.other_adult
        )
        self.new_adult = state_or_scaled_national(p.new_adult, p.national.new_adult)
        self.disabled = (
            state_or_scaled_national(p.disabled, p.national.disabled)
            * p.disabled_non_institutional_factor
        )
        self.aged = (
            state_or_scaled_national(p.aged, p.national.aged)
            * p.aged_non_institutional_factor
        )
