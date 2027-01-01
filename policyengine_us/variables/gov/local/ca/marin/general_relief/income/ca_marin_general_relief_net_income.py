from policyengine_us.model_api import *


def case_income(spm_unit, year, parameters):
    """Annual net income and the people whose SSI it includes."""
    person = spm_unit.members
    total = spm_unit("spm_unit_paycheck_withholdings", year)
    gross = person("ca_marin_general_relief_gross_income", year)
    capi = spm_unit("ca_marin_general_relief_countable_capi", year)
    included = np.ones(person.count, dtype=bool)
    # The July 2025 standards first cover a full income year in 2026.
    if year.start >= (2026, 1, 1):
        months = np.zeros(person.count, dtype=int)
        for month in year.get_subperiods(MONTH):
            months = months + person("ca_marin_general_relief_eligible_person", month)
        applicant = months == MONTHS_IN_YEAR
        stable = (spm_unit.sum(applicant) == 1) & (spm_unit.sum(months > 0) == 1)
        # Sections 4.6.1 and 4.6.3. Only separate independent adult
        # filers. Keep pooling if a spouse, partner or dependent could
        # belong to the applicant's case despite separate returns.
        tax = person.tax_unit
        status = tax("filing_status", year)
        partner = tax("ca_separate_return", year)
        linked = (
            person("is_tax_unit_dependent", year)
            | person("claimed_as_dependent_on_another_return", year)
            | person("claimable_as_dependent_on_another_return", year)
            | person("is_tax_unit_spouse", year)
            | person.family("is_married", year)
            | tax("cohabitating_spouses", year)
            | tax("tax_unit_is_joint", year)
            | (status == status.possible_values.SEPARATE)
            | (partner != partner.possible_values.NOT_ENTERED)
        )
        p = parameters(year).gov.local.ca.marin.general_relief.eligibility
        adult = person("age_in_month", year.first_month) >= p.age_threshold
        head = person("is_tax_unit_head", year)
        independent = (
            adult
            & head
            & ~linked
            & (tax.nb_persons() == 1)
            & (person.marital_unit.nb_persons() == 1)
        )
        separate = (
            stable
            & ~spm_unit.any(~independent)
            & ~spm_unit("spm_unit_is_married", year)
        )
        # Mirror spm_unit_paycheck_withholdings once per return. A direct
        # total without matching components cannot be assigned to a case.
        deductions = head * (
            tax("employee_payroll_tax", year)
            + tax("state_withheld_income_tax", year)
            + tax("income_tax_before_credits", year)
            - tax("excess_advance_ptc_repayment", year)
        )
        # Allow 8–17 float32 steps for summation drift ($0.40 at $400,000).
        separate = separate & np.isclose(
            spm_unit.sum(deductions), total, rtol=1e-6, atol=0.005
        )
        included = applicant | ~spm_unit.project(separate)
        total = where(separate, spm_unit.sum(deductions * included), total)
    return max_(spm_unit.sum(gross * included) + capi - total, 0), included


class ca_marin_general_relief_net_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = (
        "Net income under the Marin County General Relief after mandatory deductions"
    )
    definition_period = YEAR
    defined_for = "in_marin"
    reference = (
        "https://marin.granicus.com/DocumentViewer.php?file=marin_ce4ed1aaf509aaf7176c360d26f8f1c6.pdf#page=11",
        "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=20",
    )

    def formula(spm_unit, period, parameters):
        net_income, _ = case_income(spm_unit, period, parameters)
        return net_income
