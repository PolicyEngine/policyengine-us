from policyengine_us.model_api import *


class eitc_childless_age_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Meets the federal childless EITC age test"
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/pdf/USCODE-2023-title26-subtitleA-chap1-subchapA-partIV-subpartC-sec32.pdf#page=2",
        "https://www.govinfo.gov/content/pkg/PLAW-117publ2/pdf/PLAW-117publ2.pdf#page=150",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # Read the age parameters by path so state reforms can branch on them.
        p = parameters.gov.irs.credits.eitc.eligibility.age
        if period.start.year == 2021:
            student = person("is_eitc_specified_student", period)
        else:
            student = person("is_full_time_student", period)
        minimum = where(student, p.min_student(period), p.min(period))
        if period.start.year == 2021:
            minimum = where(
                person("is_eitc_qualified_youth", period),
                p.min_qualified_youth(period),
                minimum,
            )
        age = person("age", period)
        # The maximum is the oldest eligible age in completed years.
        in_range = (age >= minimum) & (np.floor(age) <= p.max(period))
        # An unrelated resident who is neither a filer nor a dependent has no
        # part in this return, so their age doesn't count.
        return tax_unit.any(in_range & on_federal_return(person, period))
