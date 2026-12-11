from policyengine_us.model_api import *


def eceap_countable_family_income(
    spm_unit, person, period, parameters, unrelated=False, application_year=None
):
    sources = parameters(period).gov.states.wa.dcyf.eceap.income_sources
    income = 0
    for name in sources:
        variable = person.entity.get_variable(name, check_existence=True)
        if variable.entity.is_person:
            amount = spm_unit.sum(where(unrelated, 0, add(person, period, [name])))
        else:
            amount = add(spm_unit, period, [name])
        income = income + amount

    # PAO-45(4)(h): Social Security issued in a child's name is excluded.
    if application_year is None or application_year == period:
        is_child = person("is_child", period)
    else:
        # Core stores annual ages as a single array with defaults for omitted
        # people. Estimate each recipient's age when the income was received.
        years_elapsed = application_year.start.year - period.start.year
        is_child = person("age", application_year) - years_elapsed < 18
    social_security = spm_unit.sum(
        where(unrelated | is_child, 0, person("social_security", period))
    )
    # PAO-45(3): the input is limited to documented, court-ordered payments
    # made by parents or guardians of ECEAP applicants in the family.
    support_paid = spm_unit.sum(max_(person("wa_eceap_child_support_paid", period), 0))
    return max_(income + social_security - support_paid, 0).astype(np.float32)


class wa_eceap_family_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington ECEAP family income"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Calendar-year ordinary countable income of the SPM family. Exclude "
        "Social Security issued in a child's name, using is_child (age under "
        "18) in the income year, and deduct positive qualifying support paid, "
        "with income floored at zero. SSI remains countable. A directly "
        "supplied amount is treated as verified countable income. The family "
        "may have lived in another state in its income year. The monthly "
        "application assessment excludes income of unrelated placements."
    )
    reference = (
        # PDF pages 44-45.
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=44",
        "https://www.dcyf.wa.gov/sites/default/files/forms/05-006.pdf#page=8",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=49",
    )

    def formula(spm_unit, period, parameters):
        return eceap_countable_family_income(
            spm_unit, spm_unit.members, period, parameters
        )
