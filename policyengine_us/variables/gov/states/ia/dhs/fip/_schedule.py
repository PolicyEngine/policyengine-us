from policyengine_us.model_api import *


def fip_standard(size, max_size, schedule):
    capped_size = max_(1, min_(size, max_size)).astype(int)
    extra = max_(size - capped_size, 0)
    return where(size > 0, schedule.main[capped_size] + schedule.additional * extra, 0)
