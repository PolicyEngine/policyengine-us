from policyengine_core.data_structures.unit import Unit

from policyengine_us.system import system

income = system.parameters.gov.states.ca.tax.income


def test_ca_personal_exemption_describes_a_credit():
    assert income.exemptions.amount.description == (
        "California allows this tax credit for each personal, blind, and senior exemption."
    )


def test_ca_dependent_exemption_describes_a_credit():
    assert income.exemptions.dependent_amount.description == (
        "California allows this tax credit for each dependent exemption."
    )


def test_ca_surtax_uses_the_name_on_form_540():
    assert income.mental_health_services.metadata["label"] == (
        "California Behavioral Health Services Tax"
    )
    assert "Behavioral Health Services Tax" in income.mental_health_services.description


def test_ca_tax_scale_thresholds_use_the_core_usd_unit():
    for scale in (*income.rates.children.values(), income.mental_health_services):
        for bracket in scale.brackets:
            assert bracket.threshold.metadata["unit"] == Unit.USD
