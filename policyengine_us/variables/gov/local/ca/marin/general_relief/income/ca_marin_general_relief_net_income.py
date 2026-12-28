from policyengine_us.model_api import *


class ca_marin_general_relief_net_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = (
        "Net income under the Marin County General Relief after mandatory deductions"
    )
    definition_period = YEAR
    defined_for = "in_marin"
    reference = (
        "https://marin.granicus.com/DocumentViewer.php?file=marin_ce4ed1aaf509aaf7176c360d26f8f1c6.pdf#page=11",
        "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=20",
    )

    def formula(spm_unit, period, parameters):
        # Section 4.6.1 counts spouses' income but excludes CAPI paid
        # to someone in a separate case.
        gross_income = add(
            spm_unit,
            period,
            [
                "ca_marin_general_relief_gross_income",
                "ca_marin_general_relief_countable_capi",
            ],
        )
        # The Standards allow only mandatory deductions (income tax, Social
        # Security, Medicare, State Disability/Unemployment Insurance). We use
        # paycheck withholdings (payroll taxes, including the State Disability
        # Insurance contribution, and income tax) as the proxy.
        paycheck_withholdings = spm_unit("spm_unit_paycheck_withholdings", period)
        return max_(gross_income - paycheck_withholdings, 0)
