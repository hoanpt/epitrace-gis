import { useEffect, useRef, useState } from "react";
import cytoscape from "cytoscape";
import { GitFork, AlertCircle } from "lucide-react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import { Card } from "@/components/ui/Primitives";

export function GraphPage() {
  const { outbreaks, selectedOutbreakId, setSelectedOutbreakId, selectedCaseId, selectEntity } = useApp();
  const [cases, setCases] = useState<any[]>([]);
  const [rootCaseId, setRootCaseId] = useState<string>("");
  const [maxDepth, setMaxDepth] = useState<number>(3);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [graphData, setGraphData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const cyRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api
      .getCases(selectedOutbreakId ? { outbreak_id: selectedOutbreakId } : undefined)
      .then((cs) => {
        setCases(cs);
        if (selectedCaseId && cs.some((c: any) => c.id === selectedCaseId)) {
          setRootCaseId(selectedCaseId);
        } else if (cs.length > 0 && !rootCaseId) {
          setRootCaseId(cs[0].id);
        }
      })
      .catch((e) => setError(e?.message || "Không thể tải danh sách ca gốc."));
  }, [selectedOutbreakId]);

  useEffect(() => {
    if (!rootCaseId) return;
    const params: Record<string, string> = {
      root_case_id: rootCaseId,
      max_depth: String(maxDepth),
    };
    if (selectedOutbreakId) params.outbreak_id = selectedOutbreakId;
    if (statusFilter) params.verification_status = statusFilter;

    api
      .getGraph(params)
      .then((g) => {
        setGraphData(g);
        setError(null);
      })
      .catch((e) => setError(e?.message || "Không thể tải đồ thị dịch tễ."));
  }, [rootCaseId, maxDepth, selectedOutbreakId, statusFilter]);

  useEffect(() => {
    if (!graphData || !cyRef.current) return;

    const elements: any[] = [];
    for (const n of graphData.nodes) {
      elements.push({
        data: {
          id: n.id,
          label: n.label,
          node_type: n.node_type,
          classification: n.classification,
          f_level: n.f_level,
          is_root: n.is_root,
          person_id: n.person_id,
          case_id: n.case_id,
        },
      });
    }
    for (const e of graphData.edges) {
      elements.push({
        data: {
          id: e.id,
          source: e.source,
          target: e.target,
          label: e.label,
          style_kind: e.style_kind,
        },
      });
    }

    const cy = cytoscape({
      container: cyRef.current,
      elements,
      layout: { name: "breadthfirst", directed: false, padding: 30, spacingFactor: 1.35 },
      style: [
        {
          selector: "node",
          style: {
            label: "data(label)",
            "text-wrap": "wrap",
            "text-valign": "center",
            "text-halign": "center",
            "font-size": 10,
            width: 82,
            height: 46,
            shape: "round-rectangle",
            "background-color": "#0f766e",
            color: "#ffffff",
            "border-width": 2,
            "border-color": "#ffffff",
          },
        },
        {
          selector: 'node[classification = "confirmed"]',
          style: { "background-color": "#dc2626" },
        },
        {
          selector: 'node[classification = "probable"]',
          style: { "background-color": "#ea580c" },
        },
        {
          selector: 'node[classification = "suspected"]',
          style: { "background-color": "#d97706" },
        },
        {
          selector: 'node[node_type = "event"]',
          style: { shape: "diamond", "background-color": "#4f46e5", width: 92, height: 54 },
        },
        {
          selector: "node[?is_root]",
          style: { "border-width": 4, "border-color": "#facc15" },
        },
        {
          selector: "edge",
          style: {
            width: 2.5,
            "line-color": "#0f766e",
            "target-arrow-color": "#0f766e",
            "target-arrow-shape": "triangle",
            "curve-style": "bezier",
            label: "data(label)",
            "font-size": 8.5,
            "text-background-color": "#ffffff",
            "text-background-opacity": 0.85,
            "text-background-padding": "2px",
          },
        },
        {
          selector: 'edge[style_kind = "pending_review"]',
          style: { "line-style": "dashed", "line-color": "#d97706", "target-arrow-color": "#d97706" },
        },
        {
          selector: 'edge[style_kind = "hypothesized"]',
          style: { "line-style": "dotted", "line-color": "#4f46e5", "target-arrow-color": "#4f46e5" },
        },
        {
          selector: 'edge[style_kind = "rejected"]',
          style: { "line-style": "dashed", "line-color": "#ef4444", "target-arrow-shape": "none", opacity: 0.45 },
        },
        {
          selector: 'edge[style_kind = "unknown_direction"], edge[style_kind = "uncertain"]',
          style: { "line-style": "dashed", "line-color": "#64748b", "target-arrow-shape": "none" },
        },
      ],
    });

    cy.on("tap", "node", (evt) => {
      const d = evt.target.data();
      if (d.person_id) {
        selectEntity(d.person_id, d.case_id || null);
      }
    });

    return () => {
      cy.destroy();
    };
  }, [graphData]);

  return (
    <div className="flex min-h-[calc(100vh-110px)] lg:h-[calc(100vh-88px)] flex-col p-3 sm:p-4 gap-3">
      <Card className="p-3 flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex flex-wrap items-center gap-2.5 w-full lg:w-auto">
          <div className="flex items-center gap-1.5 text-sm font-bold text-slate-900 w-full sm:w-auto">
            <GitFork className="h-4 w-4 text-teal-700" /> Đồ thị Quan hệ Dịch tễ (BFS F0..Fn)
          </div>

          <select
            value={selectedOutbreakId}
            onChange={(e) => setSelectedOutbreakId(e.target.value)}
            className="w-full sm:w-auto max-w-full rounded border border-slate-300 px-2 py-1.5 text-xs"
          >
            {outbreaks.map((ob) => (
              <option key={ob.id} value={ob.id}>
                {ob.name}
              </option>
            ))}
          </select>

          <label className="text-xs flex flex-wrap sm:flex-nowrap items-center gap-1.5 w-full sm:w-auto">
            <span className="font-medium text-slate-700 shrink-0">Ca gốc (F0):</span>
            <select
              value={rootCaseId}
              onChange={(e) => setRootCaseId(e.target.value)}
              className="w-full sm:w-auto max-w-full rounded border border-slate-300 px-2 py-1.5 text-xs font-mono"
            >
              {cases.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.case_code} — {c.person_display_name}
                </option>
              ))}
            </select>
          </label>

          <label className="text-xs flex items-center gap-1.5">
            <span>Độ sâu Fn: {maxDepth}</span>
            <input
              type="range"
              min={1}
              max={6}
              value={maxDepth}
              onChange={(e) => setMaxDepth(Number(e.target.value))}
              className="w-24 accent-teal-700"
            />
          </label>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="w-full sm:w-auto rounded border border-slate-300 px-2 py-1.5 text-xs"
          >
            <option value="">Tất cả trạng thái cạnh</option>
            <option value="verified">Chỉ cạnh đã xác minh</option>
            <option value="verified,pending_review">Xác minh + Chờ thẩm định</option>
            <option value="rejected">Chỉ cạnh đã từ chối</option>
          </select>
        </div>

        <div className="text-xs text-slate-600">
          {graphData ? `${graphData.nodes.length} nút · ${graphData.edges.length} liên kết` : ""}
        </div>
      </Card>

      <div className="flex items-center gap-2 rounded-md border border-teal-200 bg-teal-50 px-3 py-2 text-xs text-teal-900">
        <AlertCircle className="h-4 w-4 shrink-0 text-teal-700" />
        <span>
          {graphData?.disclaimer ||
            "Cấp F (F0, F1, F2... Fn) là bậc khoảng cách động trên đồ thị tính từ ca gốc đang chọn, không đồng nghĩa thế hệ lây truyền."}
        </span>
      </div>

      {error && <div className="text-xs text-red-700 bg-red-50 border border-red-200 p-2 rounded">{error}</div>}

      <div className="relative flex-1 min-h-[380px] rounded-lg border border-slate-200 bg-white overflow-hidden">
        <div ref={cyRef} className="h-full min-h-[380px] w-full" />
        <div className="absolute bottom-2 right-2 max-w-[calc(100%-16px)] rounded border border-slate-200 bg-white/95 p-2 text-[10px] sm:text-[11px] space-y-0.5 shadow-sm">
          <div className="font-semibold">Kiểu đường liên kết</div>
          <div className="text-teal-700">━━━ Phơi nhiễm đã xác minh</div>
          <div className="text-amber-600">╌╌╌ Chờ điều tra viên thẩm định</div>
          <div className="text-indigo-600">┈┈┈ Giả thuyết lây truyền</div>
          <div className="text-slate-500">╌╌╌ Chưa rõ chiều / Chưa chắc chắn</div>
          <div className="text-red-500">╌╌╌ Đã từ chối</div>
        </div>
      </div>
    </div>
  );
}
