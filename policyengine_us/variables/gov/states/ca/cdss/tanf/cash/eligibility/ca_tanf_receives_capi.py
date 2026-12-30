from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.railroad_benefits import without_railroad_lump_sums
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class ca_tanf_receives_capi(Variable):
    value_type = bool
    entity = Person
    label = "California CAPI recipient for the full CalWORKs year"
    documentation = (
        "CalWORKs determines membership annually, so only full-year CAPI "
        "receipt excludes a person. Reported personal payments take priority "
        "over the family total and calculated payments. Enter ca_capi of zero "
        "for a family that does not receive CAPI."
    )
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://cdss.ca.gov/lettersnotices/entres/getinfo/acin/2016/i-48_16.pdf#page=3",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=48",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
    )

    def formula(person, period, parameters):
        # As for SSI, disregard nonrecurring railroad awards.
        people = without_railroad_lump_sums(person, period)
        # Personal CAPI amounts precede the family's resource test.
        unit = person.spm_unit.reference_entity
        family_paid = where(
            unit.project(reported(unit, "ca_capi", period)),
            person.spm_unit("ca_capi", period) > 0,
            people.spm_unit("ca_capi_eligible", period),
        )
        # Calculated CAPI can include people barred by WIC 18938 (#10482).
        # Require personal reports for statuses CalWORKs does not aid.
        calculated = family_paid & person(
            "ca_tanf_immigration_status_eligible_person", period
        )
        every_month = np.ones(person.count, dtype=bool)
        known = np.zeros(person.count, dtype=bool)
        for month in period.get_subperiods(MONTH):
            cents = np.rint(people("ca_capi_person", month).astype(float) * 100)
            own = reported(person, "ca_capi_person", month)
            # Core fills unreported rows with zero when another person reports
            # a month (#810). Use the remaining months if there are any.
            missing = ~own & has_input_for_period(
                person.simulation, "ca_capi_person", month
            )
            every_month &= missing | ((cents > 0) & (own | calculated))
            known |= ~missing
        return every_month & known
