from policyengine_us.model_api import *


class IDICCPTimeCategory(Enum):
    FULL_TIME = "Full Time"
    PART_TIME = "Part Time"


class id_iccp_time_category(Variable):
    value_type = Enum
    entity = Person
    possible_values = IDICCPTimeCategory
    default_value = IDICCPTimeCategory.FULL_TIME
    definition_period = MONTH
    label = "Idaho Child Care Program time category"
    defined_for = StateCode.ID
    reference = (
        "https://acf.gov/sites/default/files/documents/occ/4.4.1c-FFY2022.pdf#page=3",
        "https://adminrules.idaho.gov/rules/current/16/160612.pdf#page=13",
        "https://publicdocuments.dhw.idaho.gov/WebLink/DocView.aspx?dbid=0&id=19508&repo=PUBLIC-DOCUMENTS",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.id.dhw.iccp.time_category
        # NOTE: Idaho sets full-time payment by the parent's weekly qualifying
        # activity hours (IDAPA 16.06.12.201.01). Parent activity hours are not
        # modeled, so the child's weekly hours of care stand in for them.
        hours_per_week = person("childcare_hours_per_week", period.this_year)
        return where(
            hours_per_week >= p.full_time_hours,
            IDICCPTimeCategory.FULL_TIME,
            IDICCPTimeCategory.PART_TIME,
        )
