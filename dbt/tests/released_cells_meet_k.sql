select *
from {{ ref('public_procedure_counts') }}
where suppressed = 0
  and released_patient_count < k_threshold
