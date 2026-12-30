from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_is_married,
)


def _ssi_parental_deeming_child(person, period):
    # SSI excludes married minors and minors who head a household.
    # 42 USC 1382c(c), (f)(2)(A) and 20 CFR 416.1101, 416.1165, 416.1856.
    year = period.this_year
    return (
        person("is_child", year)
        & ~_ssi_is_married(person, year)
        & ~person("is_household_head", year)
        # POMS SI 01310.140 B.1.b requires a shared residence.
        # The annual flag excludes people receiving free shelter all month.
        & ~person.household("is_homeless", year)
    )
