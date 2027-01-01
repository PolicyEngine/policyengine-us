from policyengine_us.model_api import *


def ga_tanf_standard_for_size(standard, max_table_size, size):
    """Table amount for a unit size, with the per-person increment past the
    table and zero for an empty unit."""
    size = size.astype(int)
    capped_size = np.clip(size, 1, max_table_size)
    increment = max_(size - max_table_size, 0) * standard.additional
    return where(size > 0, standard.base[capped_size] + increment, 0)
