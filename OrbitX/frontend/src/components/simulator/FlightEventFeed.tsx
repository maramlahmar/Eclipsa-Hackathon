import { AlertTriangle, Bell, Check, CircleDot } from "lucide-react";
import type { FlightEvent } from "../../features/uav/types";

export function FlightEventFeed({ events, visibleEvents, paused, onPauseToggle, onReplay }: {
  events: FlightEvent[];
  visibleEvents: number;
  paused: boolean;
  onPauseToggle: () => void;
  onReplay: () => void;
}) {
  return (
    <>
      <div className="flight-feed-header">
        <div><div className="panel-title-row"><span className="panel-heading-icon orange-icon"><Bell size={15} /></span><h2>Mission alerts · EOC replay feed</h2></div><p>Updates appear one at a time under the route</p></div>
        <div className="flight-feed-controls"><span>{Math.min(visibleEvents, events.length)} / {events.length} updates</span><button className="secondary-button" onClick={onPauseToggle} disabled={visibleEvents >= events.length}>{paused ? "Resume feed" : "Pause feed"}</button><button className="secondary-button" onClick={onReplay}>Replay</button></div>
      </div>
      <div className="flight-event-feed" role="log" aria-live="polite" aria-relevant="additions">
        {events.slice(0, visibleEvents).map((event, index) => <article key={event.time + event.title} className={`flight-event flight-event-${event.tone}`} style={{ animationDelay: `${index === visibleEvents - 1 ? 0 : 0}ms` }}><div className="flight-event-icon">{event.tone === "critical" ? <AlertTriangle size={15} /> : event.tone === "success" ? <Check size={15} /> : <CircleDot size={14} />}</div><div className="flight-event-body"><div className="flight-event-heading"><b>{event.title}</b><time>{event.time}</time></div><p>{event.detail}</p></div></article>)}
        {!paused && visibleEvents < events.length && <div className="flight-typing"><i /><i /><i />Receiving next simulated update…</div>}
        {visibleEvents >= events.length && <div className="flight-feed-complete"><Check size={14} />Replay sequence complete · all messages are local demo data.</div>}
      </div>
    </>
  );
}
