# Public Safety Contract

## Data origin

Every person, encounter, procedure, date, code, location, and identifier is generated locally. Synthetic identifiers use the visible `syn-` prefix. No source file or record comes from a health provider, employer, customer, or private workspace.

## Clean-room boundary

The schema, code, thresholds, names, and examples were designed for this repository. They do not reproduce a production schema, endpoint, query, dashboard, decision rule, or access model.

## Publication boundary

The public mart contains only these dimensions and controls:

- synthetic centre code;
- broad synthetic region;
- broad age band;
- synthetic procedure category;
- released patient and procedure counts;
- suppression flag and configured k threshold.

It contains no patient identifier, encounter identifier, exact birth date, exact event timestamp, free text, address, contact field, or row-level JSON.

## Suppression rule

A cell is released only when its distinct synthetic patient count is at least `k`. A suppressed row retains its dimensions and decision flag but publishes neither its patient count nor its procedure count. The audit records the decision without recording the hidden count.

## Safe extension checklist

Before adding a field or example:

1. generate it locally;
2. verify that it cannot reveal a real person or organisation;
3. keep raw and public schemas separate;
4. add a data-quality or privacy test;
5. document the public purpose and limitation;
6. scan the complete tracked tree before release.
