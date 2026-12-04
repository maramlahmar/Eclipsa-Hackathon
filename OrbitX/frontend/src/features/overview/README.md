# Overview feature

`OverviewPage` composes the national operations summary from shared dashboard, incident, map, and layout components. `OverviewCharts` owns the overview-specific activity and FRP charts. Incident and observation scenario records are maintained in `features/incidents/scenarioData.ts` so the other screens can reuse the same dataset.
