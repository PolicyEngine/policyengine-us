from policyengine_us.model_api import *


def drop_cents(annual_amount):
    """Monthly share of an annual amount, rounded down to a whole dollar.

    Income is worked out in single precision, so allow a cent a year, and four
    storage steps for large amounts. Monthly income in whole cents, half of it
    counted, can't fall short of a whole dollar by less than six cents a year.
    A yearly amount within a cent of a whole monthly dollar counts as that dollar.
    """
    steps = 4 * np.spacing(np.abs(annual_amount).astype(np.float32))
    tolerance = np.maximum(steps, 0.01)
    return np.floor((annual_amount.astype(float) + tolerance) / MONTHS_IN_YEAR)


class ca_tanf_grant_before_minimum(Variable):
    value_type = float
    entity = SPMUnit
    label = "CalWORKs grant before the minimum payment rule"
    unit = USD
    definition_period = MONTH
    defined_for = "ca_tanf_eligible"
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
        "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/12EAS.docx",
    )

    def formula(spm_unit, period, parameters):
        year = period.this_year
        maximum_payment = spm_unit("ca_tanf_maximum_payment", year) / MONTHS_IN_YEAR
        pregnancy_special_need = spm_unit("ca_tanf_pregnancy_special_need", period)
        # MPP 44-315.34 rounds net nonexempt income to the next lower dollar.
        countable_income = drop_cents(
            spm_unit("ca_tanf_countable_income_recipient", year)
        )
        # SSI/SSP recipients are excluded from the AU (MPP 82-832.1(d)), so
        # they are left out of both sides of the immigration proration.
        person = spm_unit.members
        is_member = person("ca_tanf_is_assistance_unit_member", year)
        immigration_eligible = person(
            "ca_tanf_immigration_status_eligible_person", year
        )
        eligible_members = spm_unit.sum(immigration_eligible & is_member)
        au_size = spm_unit("ca_tanf_assistance_unit_size", year)
        prorated_fraction = np.zeros_like(au_size, dtype=float)
        mask = au_size != 0
        prorated_fraction[mask] = eligible_members[mask] / au_size[mask]
        # The immigration proration applies to the MAP and income only. The
        # pregnancy special need already counts only eligible pregnant AU
        # members, and MPP 44-315.33-.38 add it in full to the MAP before
        # income is deducted (WIC 11450(a)(1); MPP 44-315.46).
        maximum_aid = prorated_fraction * maximum_payment + pregnancy_special_need
        benefit = max_(maximum_aid - prorated_fraction * countable_income, 0)
        # Cap the benefit at the MAP plus special needs for the AU
        # (MPP 44-315.38) so negative income cannot inflate it.
        return min_(benefit, maximum_aid)
