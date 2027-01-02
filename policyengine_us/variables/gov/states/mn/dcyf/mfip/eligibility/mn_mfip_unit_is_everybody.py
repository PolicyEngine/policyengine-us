from policyengine_us.model_api import *


class mn_mfip_unit_is_everybody(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Everybody in a Minnesota family is in its MFIP unit"
    documentation = (
        "MFIP leaves out recipients of SSI or Minnesota Supplemental Aid, foster "
        "children, undocumented members and nonimmigrants such as students and "
        "temporary workers. A child in foster care in any month counts as left out "
        "for the whole year here, because SNAP counts a twelfth of the year's tanf "
        "amount in every month."
    )
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.17#stat.142G.17.3",
        "https://www.revisor.mn.gov/statutes/cite/142G.11#stat.142G.11.1",
    )
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        status = person("immigration_status", year)
        statuses = status.possible_values
        left_out = (
            (person("ssi", period) > 0)
            | person("receives_ssi", period)
            | (person("mn_msa_person", period) > 0)
            | any_month(person, year, ["is_in_foster_care"])
            # 142G.11, subd. 1(d).
            | (status == statuses.UNDOCUMENTED)
            | (status == statuses.NONIMMIGRANT)
        )
        return ~spm_unit.any(left_out) & spm_unit(
            "mn_mfip_family_is_parents_and_children", year
        )
