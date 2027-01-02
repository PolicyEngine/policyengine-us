from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    income_is_in_case,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.ky.dcbs.ktap.income.ky_ktap_gross_earned_income import (
    gross_without_losses,
    is_clear_member,
)


def farm_rent(person, period):
    """MS 2770 D.2, revised September 1, 2021: farm profit without own work."""
    year = period.this_year
    rent = max_(person("farm_rent_income", year), 0)
    if period.start < (2021, 9, 1) or not np.any(rent > 0):
        return np.zeros(person.count)
    included = income_is_in_case(person, year) & is_clear_member(person, year)
    # An entered monthly total already holds the rent.
    entered = reported(person, "tanf_gross_unearned_income", period)
    return where(included & ~entered, rent, 0) / MONTHS_IN_YEAR


class ky_ktap_gross_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kentucky K-TAP monthly unearned income after gross income exclusions"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 135, 151-152
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIII.pdf#page=135",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=8",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10142/document.engrossed.pdf#page=8",
    )
    defined_for = StateCode.KY

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ky.dcbs.ktap.income.deductions
        person = spm_unit.members
        member = person("ky_ktap_benefit_group_member", period)
        income = gross_without_losses(
            person,
            period,
            "unearned",
            parameters(period).gov.hhs.tanf.cash.income.sources,
            ("rental_income",),
        )
        income = income + farm_rent(person, period)
        gross_unearned = spm_unit.sum(
            where(
                member,
                income - person("ky_ktap_exempt_interest", period),
                0,
            )
        )
        child_support = spm_unit.sum(
            where(member, person("child_support_received", period), 0)
        )
        # MS 2610(D): support for an SSI child may be paid to a caregiver.
        # Amounts paid directly to nonmembers were already removed above.
        # If every child receives SSI, the support is for them. Otherwise the
        # household says which part is.
        child = person("ky_ktap_is_child", period)
        ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        only_ssi = spm_unit.any(child & ssi) & ~spm_unit.any(child & ~ssi)
        entered = max_(spm_unit("ky_ktap_support_for_ssi_children", period), 0)
        for_ssi = where(only_ssi, child_support, min_(child_support, entered))
        remaining = child_support - for_ssi
        return gross_unearned - for_ssi - min_(remaining, p.child_support_disregard)
