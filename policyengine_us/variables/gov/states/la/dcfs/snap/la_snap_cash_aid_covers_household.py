from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)
from policyengine_us.variables.gov.states._newest_entry import newest_entry
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class la_snap_cash_aid_covers_household(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Louisiana SNAP household covered by an unpaid FITAP grant or a kinship care subsidy"
    documentation = (
        "Whether every SNAP member gets cash aid that the paid FITAP grant doesn't "
        "show: a FITAP grant below the $10 minimum, or the Kinship Care Subsidy "
        "Program (KCSP). SSI covers a member too. KCSP covers the child and one "
        "payee, so a second adult without aid of their own isn't covered."
    )
    definition_period = MONTH
    defined_for = StateCode.LA
    reference = (
        # E-281-SNAP-PO: "a FITAP recipient whose benefits are less than $10", and
        # "A payee for KCSP is considered a recipient of KCSP."
        "https://public.powerdms.com/LADCFS/documents/398402",
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)(i)",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        # B-641-1-FITAP: the unit is eligible, but no grant is paid. An entered
        # payment shows by itself whether the family gets aid.
        unpaid = spm_unit.filled_array(False, dtype=bool)
        names = {"tanf", "tanf_if_takes_up"}
        if not _payment_decides(spm_unit, year, names, parameters, {"la_fitap"}):
            unpaid = (
                spm_unit("takes_up_tanf_if_eligible", year)
                & spm_unit("la_fitap_eligible", period)
                & (spm_unit("la_fitap", period) == 0)
                & ~reported(spm_unit, "la_fitap", period)
            )
        kinship_child = newest_entry(
            person, "la_fitap_receives_kinship_care_subsidy", period
        )
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        in_fitap = spm_unit.project(unpaid) & ~person(
            "la_fitap_outside_filing_unit", period
        )
        # E-282-SNAP-PO leaves ineligible noncitizens and students out.
        left_out = person("is_snap_excluded_member", period)
        without_aid = ~(in_fitap | kinship_child | receives_ssi | left_out)
        number = spm_unit.sum(without_aid)
        may_be_payee = without_aid & ~person("is_child", year)
        has_kinship_child = spm_unit.any(kinship_child & ~left_out)
        payee_only = has_kinship_child & (number == 1) & spm_unit.any(may_be_payee)
        has_aid = has_kinship_child | (unpaid & spm_unit.any(in_fitap & ~left_out))
        return has_aid & ((number == 0) | payee_only)
