from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)

ENTRY = "current_pregnancy_month"
LAST_MONTH = 9


def _payment_covers_month(person, period):
    """Use each person's own entries this year and, for January, last December."""
    months = period.this_year.get_subperiods(MONTH)
    entries = [
        where(reported(person, ENTRY, month), person(ENTRY, month), -1)
        for month in months
    ]
    entered = np.any([entry > 0 for entry in entries], axis=0)
    if not entered.any():
        return ~entered

    def pregnant(index):
        last = np.full(person.count, -1)
        elapsed = np.zeros(person.count, dtype=int)
        for entry in entries[: index + 1]:
            # Identical entries advance through month nine. Beyond that,
            # each positive report covers its own month without extrapolation.
            changed = ((entry >= 0) & (entry != last)) | (entry > LAST_MONTH)
            last = where(changed, entry, last)
            elapsed = where(changed, 0, elapsed + 1)
        active = (last > 0) & ((elapsed == 0) | (last + elapsed <= LAST_MONTH))

        # Before the first entry, exclude only months known to precede
        # the pregnancy. A first entry of zero gives no start date.
        began_later = np.zeros(person.count, dtype=bool)
        for later in range(len(entries) - 1, index, -1):
            entry = entries[later]
            began_later = where(
                entry >= 0, (entry > 0) & (entry <= later - index), began_later
            )
        return where(last < 0, ~began_later, active)

    index = period.start.month - 1
    covered = pregnant(index)
    # MPP 44-211.652 includes the month following the report.
    if index > 0:
        covered |= pregnant(index - 1)
    else:
        december = period.last_month
        covered |= reported(person, ENTRY, december) & (person(ENTRY, december) > 0)
    return ~entered | covered


class ca_tanf_pregnancy_special_need(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs pregnancy special need payment"
    unit = USD
    documentation = (
        "The pregnancy special need amount before the CalWORKs eligibility "
        "check. Only ca_tanf, which gates on eligibility, pays it. From "
        "July 2022, a positive pregnancy month entered this year limits "
        "payment to the inferred pregnancy months and one following month. "
        "Repeated months advance through month nine, and zero ends the "
        "pregnancy. We assume the end is reported that month without a "
        "live birth. Without a positive entry the annual flag still applies."
    )
    definition_period = MONTH
    # The recipient financial test reads this payment, so CalWORKs
    # eligibility is applied in ca_tanf rather than here.
    defined_for = StateCode.CA
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=11450.",
        # MPP 44-211.61, .631 and .651-.652, pages 454, 455 and 455.1.
        "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/11EAS.docx#page=454",
        "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/11EAS.docx#page=455",
        "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/11EAS.docx#page=455.1",
        "https://cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACLs/2021/21-140.pdf#page=4",
        "https://cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACLs/2021/21-140.pdf#page=5",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
    )

    def formula(spm_unit, period, parameters):
        return pregnancy_payment(spm_unit, period, parameters)

    def formula_2022_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        covered = _payment_covers_month(person, period)
        return pregnancy_payment(spm_unit, period, parameters, covered)


def pregnancy_payment(spm_unit, period, parameters, covered=True):
    p = parameters(period).gov.states.ca.cdss.tanf.cash.special_needs
    person = spm_unit.members
    pregnant = person("is_pregnant", period.this_year)
    immigration_eligible = person(
        "ca_tanf_immigration_status_eligible_person", period.this_year
    )
    # MPP 82-832.1(d) excludes SSI/SSP recipients from the assistance unit.
    is_member = person("ca_tanf_is_assistance_unit_member", period.this_year)
    eligible = pregnant & immigration_eligible & is_member & covered
    return spm_unit.sum(eligible) * p.pregnancy
