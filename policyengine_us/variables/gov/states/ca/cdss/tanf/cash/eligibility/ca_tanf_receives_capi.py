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
        "This model determines CalWORKs membership annually, so only full-year "
        "CAPI receipt excludes a person. Reported personal payments take priority "
        "over the family total and calculated payments, and once they add up to "
        "the family total, the other months count as unpaid. Enter ca_capi of "
        "zero for a family that does not receive CAPI."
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
        unit = person.spm_unit.reference_entity
        months = period.get_subperiods(MONTH)
        cents = {
            month: np.rint(people("ca_capi_person", month).astype(float) * 100)
            for month in months
        }
        own = {month: reported(person, "ca_capi_person", month) for month in months}
        # Only what personal entries leave of a family total pays other months.
        entered = unit.sum(sum(cents[month] * own[month] for month in months))
        total = np.rint(unit("ca_capi", period).astype(float) * 100)
        # Personal CAPI amounts precede the family's resource test.
        family_paid = where(
            unit.project(reported(unit, "ca_capi", period)),
            unit.project(total > entered),
            people.spm_unit("ca_capi_eligible", period),
        )
        # Calculated CAPI can include people barred by WIC 18938 (#10482).
        # Require personal reports for statuses CalWORKs does not aid.
        calculated = family_paid & person(
            "ca_tanf_immigration_status_eligible_person", period
        )
        every_month = np.ones(person.count, dtype=bool)
        known = np.zeros(person.count, dtype=bool)
        for month in months:
            # Core fills unreported rows with zero when another person reports
            # a month (#810). Use the remaining months if there are any.
            missing = ~own[month] & has_input_for_period(
                person.simulation, "ca_capi_person", month
            )
            paid = missing | (cents[month] > 0)
            every_month &= paid & (own[month] | calculated)
            known |= ~missing
        return every_month & known
