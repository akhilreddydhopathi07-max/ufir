// Offline drawings, plain SVG drawn here: no map tiles, no chart library, no network. Points are placed by their recorded
// coordinates (longitude scaled by the cosine of the mean latitude). Labels are 16 px; a label that would overlap another
// label or a point is not drawn, and its text stays available on hover.
import { useEffect, useRef, useState, type ReactNode } from "react";

function useWidth(): [React.RefObject<HTMLDivElement>, number] {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(700);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    setW(el.clientWidth || 700);
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => setW(el.clientWidth || 700));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

type Box = { x: number; y: number; w: number; h: number };
const hit = (a: Box, b: Box) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const textW = (s: string) => [...s].reduce((n, ch) => n + (/[ఀ-౿]/.test(ch) ? 10.5 : /[A-Z0-9]/.test(ch) ? 10 : 8.6), 0);

function projector(pts: [number, number][], width: number, height: number, pad: number) {
  const lats = pts.map((p) => p[0]), lons = pts.map((p) => p[1]);
  let [a, b, c, d] = [Math.min(...lats), Math.max(...lats), Math.min(...lons), Math.max(...lons)];
  if (b - a < 0.01) { a -= 0.005; b += 0.005; }
  if (d - c < 0.01) { c -= 0.005; d += 0.005; }
  const k = Math.cos((((a + b) / 2) * Math.PI) / 180);
  const sx = (width - 2 * pad) / ((d - c) * k), sy = (height - 2 * pad) / (b - a);
  const s = Math.min(sx, sy);
  const ox = (width - (d - c) * k * s) / 2, oy = (height - (b - a) * s) / 2;
  return (lat: number, lon: number): [number, number] => [ox + (lon - c) * k * s, oy + (b - lat) * s];
}

/** A marker in the offence type's shape (the same shapes as v2's chips), so colour never carries the meaning alone. */
export function shape(sym: string, x: number, y: number, r: number): string {
  const p = (pts: [number, number][]) => "M" + pts.map(([u, v]) => `${(x + u * r).toFixed(1)},${(y + v * r).toFixed(1)}`).join("L") + "Z";
  switch (sym) {
    case "●": return `M${x - r},${y}a${r},${r} 0 1,0 ${2 * r},0a${r},${r} 0 1,0 ${-2 * r},0`;
    case "◆": return p([[0, -1.25], [1.25, 0], [0, 1.25], [-1.25, 0]]);
    case "▲": return p([[0, -1.25], [1.15, 0.85], [-1.15, 0.85]]);
    case "▼": return p([[0, 1.25], [1.15, -0.85], [-1.15, -0.85]]);
    case "✚": return p([[-0.4, -1.15], [0.4, -1.15], [0.4, -0.4], [1.15, -0.4], [1.15, 0.4], [0.4, 0.4], [0.4, 1.15], [-0.4, 1.15], [-0.4, 0.4], [-1.15, 0.4], [-1.15, -0.4], [-0.4, -0.4]]);
    case "★": return p(Array.from({ length: 10 }, (_, i) => { const a = -Math.PI / 2 + (i * Math.PI) / 5, q = i % 2 ? 0.55 : 1.3; return [q * Math.cos(a), q * Math.sin(a)] as [number, number]; }));
    default: return p([[-0.95, -0.95], [0.95, -0.95], [0.95, 0.95], [-0.95, 0.95]]);
  }
}

export type PlotPoint = { id: string; lat: number; lon: number; size: number; color: string; sym: string; inside?: string; beside?: string; title: string };
export type PlotStation = { code: string; station: string; lat: number | null; lon: number | null };

export function PointPlot({ points, stations, selected, onPick, height = 480, label, legend }: {
  points: PlotPoint[]; stations: PlotStation[]; selected?: string | null; onPick?: (id: string) => void; height?: number; label: string; legend?: ReactNode;
}) {
  const [ref, width] = useWidth();
  const st = stations.filter((s) => s.lat !== null && s.lon !== null) as (PlotStation & { lat: number; lon: number })[];
  const all: [number, number][] = [...points.map((p) => [p.lat, p.lon] as [number, number]), ...st.map((s) => [s.lat, s.lon] as [number, number])];
  if (!all.length) return null;
  const proj = projector(all, width, height, 48);
  const max = Math.max(...points.map((p) => p.size), 1);
  const placed = points.map((p) => { const [x, y] = proj(p.lat, p.lon); return { ...p, x, y, r: 14 + 20 * Math.sqrt(p.size / max) }; });
  const boxes: Box[] = placed.map((p) => ({ x: p.x - p.r, y: p.y - p.r, w: 2 * p.r, h: 2 * p.r }));
  const sq = st.map((s) => { const [x, y] = proj(s.lat, s.lon); return { ...s, x, y }; });
  sq.forEach((s) => boxes.push({ x: s.x - 6, y: s.y - 6, w: 12, h: 12 }));
  const besides = [...placed].sort((a, b) => Number(a.inside || 0) - Number(b.inside || 0)).filter((p) => p.beside).map((p) => {
    const w = textW(p.beside as string), h = 20;
    for (const b of [{ x: p.x + p.r + 6, y: p.y - h / 2, w, h }, { x: p.x - p.r - 6 - w, y: p.y - h / 2, w, h }]) {
      if (b.x >= 0 && b.x + w <= width && !boxes.some((o) => hit(o, b))) { boxes.push(b); return { id: p.id, b, text: p.beside as string }; }
    }
    return null;
  }).filter(Boolean) as { id: string; b: Box; text: string }[];
  const labels = sq.map((s) => {
    const w = textW(s.station), h = 20;
    for (const b of [{ x: s.x - w / 2, y: s.y - 30, w, h }, { x: s.x - w / 2, y: s.y + 10, w, h }, { x: s.x + 10, y: s.y - h / 2, w, h }]) {
      if (b.x >= 0 && b.x + w <= width && b.y >= 0 && b.y + h <= height && !boxes.some((o) => hit(o, b))) { boxes.push(b); return { code: s.code, b, text: s.station }; }
    }
    return null;
  }).filter(Boolean) as { code: string; b: Box; text: string }[];
  const order = [...placed].sort((a, b) => b.r - a.r);
  // a number inside a marker is drawn only when no other marker covers it and it meets no other number (the rank stays on hover)
  const nums = new Set<string>();
  const numBoxes: Box[] = [];
  for (const p of [...placed].sort((a, b) => Number(a.inside) - Number(b.inside))) {
    if (!p.inside) continue;
    const w = textW(p.inside), b = { x: p.x - w / 2, y: p.y - 9, w, h: 18 };
    const covered = placed.some((o) => o !== p && order.indexOf(o) > order.indexOf(p) && Math.hypot(o.x - p.x, o.y - p.y) < o.r + 4);
    if (!covered && !numBoxes.some((o) => hit(o, b))) { numBoxes.push(b); nums.add(p.id); }
  }
  return (
    <div ref={ref} className="plot">
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label}>
        <rect x="0" y="0" width={width} height={height} rx="12" className="plotbg" />
        {sq.map((s) => <rect key={s.code} x={s.x - 6} y={s.y - 6} width="12" height="12" className="stsq"><title>{s.station}</title></rect>)}
        {labels.map((l) => <text key={l.code} x={l.b.x + l.b.w / 2} y={l.b.y + 15} textAnchor="middle" className="stlbl">{l.text}</text>)}
        {order.map((p) => (
          <g key={p.id} className={"pt" + (selected === p.id ? " on" : "") + (onPick ? " click" : "")} tabIndex={onPick ? 0 : undefined} role={onPick ? "button" : undefined}
            aria-label={p.title} onClick={onPick ? () => onPick(p.id) : undefined} onKeyDown={onPick ? (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onPick(p.id); } } : undefined}>
            <title>{p.title}</title>
            <path d={shape(p.sym, p.x, p.y, p.r)} fill={p.color} fillOpacity={selected && selected !== p.id ? 0.45 : 0.9} className="ptshape" />
            {p.inside && nums.has(p.id) && <text x={p.x} y={p.y + 6} textAnchor="middle" className="ptnum">{p.inside}</text>}
          </g>
        ))}
        {besides.map((l) => <text key={l.id} x={l.b.x} y={l.b.y + 15} className="ptlbl">{l.text}</text>)}
      </svg>
      {legend}
    </div>
  );
}

export type Flow = { key: string; from: string; to: string; from_pt: [number, number] | null; to_pt: [number, number] | null; entries: number; title: string };
export function FlowPlot({ flows, selected, onPick, height = 480, label }: { flows: Flow[]; selected?: string | null; onPick?: (k: string) => void; height?: number; label: string }) {
  const [ref, width] = useWidth();
  const drawn = flows.filter((f) => f.from_pt && f.to_pt);
  if (!drawn.length) return null;
  const nodes = new Map<string, [number, number]>();
  drawn.forEach((f) => { nodes.set(f.from, f.from_pt as [number, number]); nodes.set(f.to, f.to_pt as [number, number]); });
  const proj = projector([...nodes.values()], width, height, 56);
  const max = Math.max(...drawn.map((f) => f.entries), 1);
  const pos = new Map([...nodes.entries()].map(([k, v]) => [k, proj(v[0], v[1])]));
  const boxes: Box[] = [...pos.values()].map(([x, y]) => ({ x: x - 7, y: y - 7, w: 14, h: 14 }));
  const labels = [...pos.entries()].map(([name, [x, y]]) => {
    const w = textW(name), h = 20;
    for (const b of [{ x: x - w / 2, y: y - 30, w, h }, { x: x - w / 2, y: y + 10, w, h }, { x: x + 10, y: y - h / 2, w, h }, { x: x - 10 - w, y: y - h / 2, w, h }]) {
      if (b.x >= 0 && b.x + w <= width && b.y >= 0 && b.y + h <= height && !boxes.some((o) => hit(o, b))) { boxes.push(b); return { name, b }; }
    }
    return null;
  }).filter(Boolean) as { name: string; b: Box }[];
  return (
    <div ref={ref} className="plot">
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label}>
        <defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0,0L10,5L0,10Z" className="arrow" /></marker></defs>
        <rect x="0" y="0" width={width} height={height} rx="12" className="plotbg" />
        {drawn.map((f) => {
          const [x1, y1] = pos.get(f.from) as [number, number], [x2, y2] = pos.get(f.to) as [number, number];
          const mx = (x1 + x2) / 2, my = (y1 + y2) / 2, dx = x2 - x1, dy = y2 - y1;
          const cx = mx - dy * 0.15, cy = my + dx * 0.15;           // bent, so the two directions between a pair do not lie on each other
          return (
            <path key={f.key} d={`M${x1},${y1}Q${cx},${cy} ${x2},${y2}`} className={"flow" + (selected === f.key ? " on" : "") + (onPick ? " click" : "")}
              strokeWidth={2 + 9 * (f.entries / max)} markerEnd="url(#arr)" tabIndex={onPick ? 0 : undefined} aria-label={f.title}
              onClick={onPick ? () => onPick(f.key) : undefined} onKeyDown={onPick ? (e) => { if (e.key === "Enter") onPick(f.key); } : undefined}><title>{f.title}</title></path>
          );
        })}
        {[...pos.entries()].map(([name, [x, y]]) => <circle key={name} cx={x} cy={y} r="7" className="node"><title>{name}</title></circle>)}
        {labels.map((l) => <text key={l.name} x={l.b.x + l.b.w / 2} y={l.b.y + 15} textAnchor="middle" className="stlbl strong">{l.name}</text>)}
      </svg>
    </div>
  );
}

export type Edge = { a: string; b: string; cases: string[]; kind: string };
/** A group as a ring: every member it shows on a circle, a line for each pair named in the same case (dashed for a lead), with the number of cases. */
export function NetworkPlot({ members, edges, label }: { members: { person_id: string; name: string }[]; edges: Edge[]; label: string }) {
  const [ref, width] = useWidth();
  const n = members.length;
  const height = Math.max(360, Math.min(560, 200 + n * 22));
  const R = Math.max(70, Math.min(width / 2 - 40, height / 2 - 50, width / 2 - 150));
  const cx = width / 2, cy = height / 2;
  const at = new Map(members.map((m, i) => { const a = -Math.PI / 2 + (2 * Math.PI * i) / Math.max(n, 1); return [m.person_id, { x: cx + R * Math.cos(a), y: cy + R * Math.sin(a), a }]; }));
  return (
    <div ref={ref} className="plot">
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label}>
        <rect x="0" y="0" width={width} height={height} rx="12" className="plotbg" />
        {edges.map((e, i) => {
          const p = at.get(e.a), q = at.get(e.b);
          if (!p || !q) return null;
          const mx = (p.x + q.x) / 2, my = (p.y + q.y) / 2, s = String(e.cases.length);
          return (
            <g key={i}>
              <line x1={p.x} y1={p.y} x2={q.x} y2={q.y} className={"edge" + (e.kind === "lead" ? " lead" : "")} />
              <rect x={mx - 6 - s.length * 5} y={my - 12} width={12 + s.length * 10} height="24" rx="12" className="edgebg" />
              <text x={mx} y={my + 6} textAnchor="middle" className="edgelbl">{s}</text>
            </g>
          );
        })}
        {members.map((m, i) => {
          const p = at.get(m.person_id)!;
          const c = Math.cos(p.a), anchor = c > 0.3 ? "start" : c < -0.3 ? "end" : "middle";
          const lx = p.x + 24 * c, ly = p.y + 26 * Math.sin(p.a) + (Math.abs(c) <= 0.3 ? (Math.sin(p.a) > 0 ? 12 : -2) : 6);
          const w = textW(m.name);
          const x0 = anchor === "start" ? lx : anchor === "end" ? lx - w : lx - w / 2;
          const fits = x0 >= 4 && x0 + w <= width - 4;              // a name that would run off the drawing is left to the numbered list below
          return (
            <g key={m.person_id}>
              <circle cx={p.x} cy={p.y} r="15" className="node big"><title>{m.name}</title></circle>
              <text x={p.x} y={p.y + 6} textAnchor="middle" className="ptnum">{i + 1}</text>
              {fits && <text x={lx} y={ly} textAnchor={anchor} className="stlbl strong">{m.name}</text>}
            </g>
          );
        })}
      </svg>
      <ol className="memberlist">{members.map((m) => <li key={m.person_id}>{m.name}</li>)}</ol>
    </div>
  );
}
