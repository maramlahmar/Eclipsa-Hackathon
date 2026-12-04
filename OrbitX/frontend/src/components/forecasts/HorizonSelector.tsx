export type ForecastHorizon = 1 | 3 | 6;

export function HorizonSelector({ value, onChange }: {
  value: ForecastHorizon;
  onChange: (value: ForecastHorizon) => void;
}) {
  return (
    <div className="horizon-switch" aria-label="Forecast horizon">
      {([1, 3, 6] as const).map((hours) => (
        <button key={hours} className={value === hours ? "horizon-active" : ""} onClick={() => onChange(hours)} aria-pressed={value === hours}>
          {hours} hour{hours > 1 ? "s" : ""}<small>scenario</small>
        </button>
      ))}
    </div>
  );
}
