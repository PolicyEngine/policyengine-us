from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._newest_entry import newest_entry


class la_snap_cash_aid_recipient(Variable):
    value_type = bool
    entity = Person
    label = "Gets Louisiana cash aid that the paid FITAP grant doesn't show"
    documentation = (
        "Whether SNAP counts this person as a recipient because of a FITAP grant "
        "that isn't paid, since it is below the $10 minimum, recouped or pending, or "
        "because of the Kinship Care Subsidy Program (KCSP), as the child or as the "
        "payee."
    )
    definition_period = MONTH
    defined_for = StateCode.LA
    reference = (
        # E-281-SNAP-PO: "a FITAP recipient whose benefits are less than $10", and
        # "A payee for KCSP is considered a recipient of KCSP."
        "https://public.powerdms.com/LADCFS/documents/398402",
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)(iv)",
    )

    # The earliest version of the manual section that was checked.
    def formula_2025_10_01(person, period, parameters):
        spm_unit = person.spm_unit
        in_fitap = spm_unit("la_fitap_grant_withheld", period) & ~person(
            "la_fitap_outside_filing_unit", period
        )
        kinship_child = newest_entry(
            person, "la_fitap_receives_kinship_care_subsidy", period
        )
        named = newest_entry(person, "la_fitap_is_kinship_care_payee", period)
        adult = ~person("is_child", period.this_year)
        only_adult = adult & (spm_unit.sum(adult) == 1)
        payee = where(spm_unit.any(named), named, only_adult)
        return in_fitap | kinship_child | (payee & spm_unit.any(kinship_child))
