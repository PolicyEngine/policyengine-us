from policyengine_us.model_api import *


class medicaid_ltss_earned_income_deposited_to_qit(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS earned income deposited to a qualified income trust"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Outside Oregon, report only non-exempt earned income deposited to a "
        "qualified income trust, or report any already-exempt earned portion "
        "(such as Florida irregular earned income under 65A-1.713(2)(b)) in "
        "medicaid_ltss_exempt_earned_income_deposited_to_qit so it is not "
        "deducted twice. In Oregon, because OAR 461-145-0540(9)(c) and ODHS "
        "IM-26-010 require depositing all monthly income into an Income Cap "
        "Trust, report actual gross monthly earned deposits and report any "
        "exempt overlap in medicaid_ltss_exempt_earned_income_deposited_to_qit. "
        "Each person's own monthly earned income validly deposited into "
        "a qualified income trust. Defaults to no deposits. Outside "
        "Washington, which has no qualified income trust exception under "
        "42 USC 1396p(d)(4)(B)(iii), the model excludes these deposits "
        "from gross earned income without allowing a negative remainder. "
        "The Texas opening-month rule can also "
        "exclude an entire identified source after verification of "
        "subsequent full deposits. An unverified partial opening-month "
        "deposit invalidates the Texas trust for this screen, restoring "
        "both income streams including their deposits. Under federal statute "
        "42 U.S.C. § 1396p(d)(4)(B)(ii) (governing over narrower state manual "
        "or regulatory payback wording such as AR MS H-111 p. 263 and OAC "
        "317:35-5-41.6(a)(6)(B)(vii); conflicts "
        "us-ar:medicaid-ltss-qit-payback-scope and "
        "us-ok:medicaid-ltss-mipt-payback-scope), callers should report deposits "
        "only to a QIT whose payback clause repays total Medicaid paid on behalf "
        "of the individual upon death, up to the remaining balance in the trust. "
        "Other trust "
        "legality, irrevocability, funding, payback terms, and deposit "
        "validity remain unmodeled."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396p#d_4_B",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/f-6800-qualified-income-trust",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=54",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month QIT deposit from carrying into later months.
        return 0
