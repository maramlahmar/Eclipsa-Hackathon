import { useI18n } from "../../i18n/I18nContext";

export type ForecastHorizon = 1 | 3 | 6;

export function HorizonSelector({ value, onChange }: {
  value: ForecastHorizon;
  onChange: (value: ForecastHorizon) => void;
}) {
  const { t } = useI18n();
  return (
    <div className="horizon-switch" aria-label={t("spread.horizon")}>
      {([1, 3, 6] as const).map((hours) => (
        <button key={hours} className={value === hours ? "horizon-active" : ""} onClick={() => onChange(hours)} aria-pressed={value === hours}>
          {hours} hour{hours > 1 ? "s" : ""}
        </button>
      ))}
    </div>
  );
}
