from policyengine_us.model_api import *


class ok_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        # OAC 340:10-3-26(7), Oklahoma Register Vol. 42, No. 20, p. 1439.
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=561",
        # OAC 340:10-3-56(a), 340:10-3-59(b), (e), and 340:10-13-1(b).
        "https://prod-ok-administrativerules.tecuity.com/api/BlobStorageGetFile?storageContainer=TitleHtml&name=Title_340.html",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.benefit
        unit_size = spm_unit("spm_unit_size", period)
        return p.payment_standard.calc(unit_size)

    def formula_2025_09_15(spm_unit, period, parameters):
        p = parameters(period).gov
        benefit = p.states.ok.dhs.tanf.benefit
        members = spm_unit.members
        receives_ssi = members("receives_ssi", period) | (members("ssi", period) > 0)
        unit_size = spm_unit("spm_unit_size", period) - spm_unit.sum(receives_ssi)

        age = members("age", period.this_year)
        student = members("is_in_secondary_school", period.this_year)
        age_limit = p.hhs.tanf.cash.eligibility.age_limit
        adult = (age >= where(student, age_limit.student, age_limit.non_student)) | (
            members("is_parent", period.this_year)
        )
        has_adult = spm_unit.any(adult & ~receives_ssi)
        # A pregnant person alone in the assistance unit uses Schedule IX.A.
        pregnant_recipient = spm_unit.any(
            members("is_pregnant", period.this_year) & ~receives_ssi
        )
        use_adult_schedule = has_adult | ((unit_size == 1) & pregnant_recipient)
        return where(
            use_adult_schedule,
            benefit.payment_standard.calc(unit_size),
            benefit.child_only_payment_standard.calc(unit_size),
        )
