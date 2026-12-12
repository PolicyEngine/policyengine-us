from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)


def spouse_unearned_income_ssi_excludes(person, period, counted_unearned):
    """An ineligible spouse's unearned income that a program counts and SSI excludes.

    SSI's deemed amounts leave out the interest and dividends 20 CFR
    416.1161(a)(26) excludes. A program that counts them adds this to the
    unearned income SSI deems from the spouse. `counted_unearned` is each
    person's own unearned income under the program's rules.

    NOTE: the allocations for ineligible children (416.1163(b)) come off
    SSI's amount only; they do not reduce the amount this returns.
    """
    excluded = person("is_ssi_ineligible_spouse", period) * (
        counted_unearned - person("ssi_unearned_income", period)
    )
    return _ssi_couple_total(person, period, excluded) - excluded
