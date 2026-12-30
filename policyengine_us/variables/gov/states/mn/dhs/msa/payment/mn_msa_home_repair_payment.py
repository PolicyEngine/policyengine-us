from policyengine_us.model_api import *


class mn_msa_home_repair_payment(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Supplemental Aid one-time payment for home repair"
    definition_period = MONTH
    defined_for = StateCode.MN
    unit = USD
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128735",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=129632",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=165170",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=cm_002306",
    )
    documentation = (
        "The July 2021 manual added cooling systems. The May 2026 edition first "
        "includes tenant-owned heating and cooling devices. Any available resources "
        "reduce the approved expense."
    )

    def formula(person, period):
        repair = person("mn_msa_home_repair_type", period)
        kind = repair.possible_values
        covered = repair == kind.OWNER_REPAIR
        if period.start >= (2021, 7, 1):
            covered = covered | (repair == kind.OWNER_COOLING)
        if period.start >= (2026, 5, 1):
            covered = covered | (repair == kind.TENANT_DEVICE)
        cost = person("mn_msa_home_repair_cost", period)
        resources = max_(person("mn_msa_home_repair_resources", period), 0)
        return covered * max_(cost - resources, 0)
