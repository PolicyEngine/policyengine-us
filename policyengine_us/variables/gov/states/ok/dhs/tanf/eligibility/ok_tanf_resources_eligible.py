from policyengine_us.model_api import *


class ok_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oklahoma TANF resources eligible"
    definition_period = MONTH
    reference = (
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=564",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/searchcenter/okdhsformresults/c-1.pdf#page=5",
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os56.pdf#page=115",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-10%20Circulation.pdf#page=18",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.resources
        total = spm_unit("spm_unit_cash_assets", period.this_year)
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        # OAC 340:10-3-57(a)(1), (3) excludes the parent's own resources.
        # Subtract identifiable excluded assets from the unit total so the
        # calculation also accepts an aggregate cash assets input.
        components = spm_unit.simulation.tax_benefit_system.get_variable(
            "spm_unit_cash_assets"
        ).adds
        person_assets = add(person, period.this_year, components)
        excluded_assets = spm_unit.sum(~member * person_assets)
        resources = max_(total - excluded_assets, 0)
        resources = resources + spm_unit("ok_tanf_countable_vehicle_equity", period)
        # Candidate: us-ok:tanf-maximum-reserve-boundary
        return np.round(resources.astype(np.float64), 2) <= p.limit
