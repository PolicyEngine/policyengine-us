from policyengine_us.model_api import *


class ne_liheap_self_employment_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Nebraska LIHEAP self-employment income before any farm loss"
    defined_for = StateCode.NE
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(3)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(7)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(i)",
        # 475 NAC 3-002.02(A)(ii) (page 28) and 3-002.04(B) (pages 37-38),
        # text in effect from July 28, 2026.
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=28",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=37",
        # 475 NAC 3-002.04(B)(i), text in effect for FY2026 (page 44).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/historical-chapter-pdfs/475%20NAC%203%20(09-17-2024)-202607280000.pdf#page=44",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        # We interpret the farm exception to preclude offsetting losses
        # between other businesses (see ne_liheap_active_partnership_s_corp_income).
        # For the offset against other income see
        # ne_liheap_farm_loss. The inputs are already net of business expenses,
        # so no further deduction is taken. They are tax figures: they deduct
        # depreciation, which 7 CFR 273.11(b)(2)(iii) disallows, and Nebraska's
        # 49% expense disregard for a business without a tax return is not
        # modeled.
        p = parameters(period).gov.states.ne.dhhs.liheap
        income = 0
        countable = person("snap_countable_earner", period.first_month)
        for source in p.earned_income_sources:
            # Every earned source but wages is self-employment.
            if source == "employment_income":
                continue
            amount = person(source, period)
            if source == "other_net_gain_person":
                # 7 CFR 273.11(a)(2)(i) includes gains before deducting
                # costs. Assume the gain belongs to the losing business.
                # Split unused costs like the gain, across filers only.
                filer = person("is_tax_unit_head", period) | person(
                    "is_tax_unit_spouse", period
                )
                loss = max_(-person("self_employment_income", period), 0) + max_(
                    -person("sstb_self_employment_income", period), 0
                )
                # Only farms below the proceeds threshold need this offset.
                # ne_liheap_farm_loss already offsets qualifying losses.
                meets_threshold = person(
                    "ne_liheap_farm_meets_proceeds_threshold", period
                )
                loss = (
                    loss
                    + max_(-person("farm_operations_income", period), 0)
                    * ~meets_threshold
                )
                total_loss = person.tax_unit.sum(loss * filer)
                amount = amount - total_loss / max_(person.tax_unit.sum(filer), 1)
            # 7 CFR 273.9(b)(1)(ii) includes roomer and boarder payments
            # in the earnings excluded by (c)(7) for schoolchildren.
            # The work-study exclusion in (c)(3) covers only work-study pay.
            if source == "ne_liheap_room_and_board_income":
                amount = amount * ~person(
                    "snap_excluded_child_earner", period.first_month
                )
            else:
                amount = amount * countable
            income = income + max_(amount, 0)
        share = person("ne_liheap_income_share", period)
        return spm_unit.sum(income * share)
