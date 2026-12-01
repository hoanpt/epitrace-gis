import { useEffect, useState } from "react";
import { Radar, ShieldCheck, BookOpen, ScrollText, CheckCircle2 } from "lucide-react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import { VERIFICATION_LABELS, formatVnDateTime } from "@/lib/format";
import { Badge, Button, Card } from "@/components/ui/Primitives";

export function AnalysisRulesAuditPage() {
  const { selectedOutbreakId, hasPermission } = useApp();
  const [subTab, setSubTab] = useState<"spatial" | "rules" | "audit">("spatial");
  const [spatialRes, setSpatialRes] = useState<any>(null);
  const [clustersRes, setClustersRes] = useState<any>(null);
  const [rules, setRules] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [distanceM, setDistanceM] = useState(100);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const runSpatial = async (persist = false) => {
    if (!selectedOutbreakId) return;
    try {
      const [sp, cl] = await Promise.all([
        api.analyzeSpatialTemporal({
          outbreak_id: selectedOutbreakId,
          distance_threshold_m: distanceM,
          persist_candidates: persist,
        }),
        api.getClusters(selectedOutbreakId),
      ]);
      setSpatialRes(sp);
      setClustersRes(cl);
      if (persist) setStatusMsg("Đã lưu ứng viên mới ở trạng thái Chờ thẩm định / Chưa chắc chắn.");
      setError(null);
    } catch (e: any) {
      setError(e?.message || "Không thể chạy phân tích không gian-thời gian.");
    }
  };

  const loadRulesAndAudit = async () => {
    try {
      const rls = await api.getRules();
      setRules(rls);
      if (hasPermission("audit:read")) {
        const logs = await api.getAuditLogs(80);
        setAuditLogs(logs);
      }
    } catch (e: any) {
      setError(e?.message);
    }
  };

  useEffect(() => {
    if (selectedOutbreakId && hasPermission("gis:read")) {
      runSpatial(false);
    }
    loadRulesAndAudit();
  }, [selectedOutbreakId]);

  const handleApproveRule = async (ruleId: string) => {
    try {
      await api.approveRule(ruleId, {
        approval_notes: "Phê duyệt quy tắc vận hành từ giao diện Trưởng nhóm",
        retire_previous: false,
      });
      setStatusMsg("Đã phê duyệt phiên bản quy tắc.");
      loadRulesAndAudit();
    } catch (e: any) {
      setError(e?.message);
    }
  };

  return (
    <div className="p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Phân tích GIS-Thời gian, Quy tắc Bệnh &amp; Kiểm toán</h1>
          <p className="text-xs text-slate-500">
            Mọi gợi ý giao thoa không gian-thời gian đều phải qua điều tra viên thẩm định; quy tắc dự thảo không tự động kích hoạt.
          </p>
        </div>
        <div className="flex gap-1.5 rounded-lg border border-slate-200 bg-white p-1 text-xs">
          <button
            onClick={() => setSubTab("spatial")}
            className={`rounded px-3 py-1.5 font-medium ${subTab === "spatial" ? "bg-teal-700 text-white" : "text-slate-700"}`}
          >
            <Radar className="inline h-3.5 w-3.5 mr-1" /> Không gian-Thời gian &amp; Cụm ca
          </button>
          <button
            onClick={() => setSubTab("rules")}
            className={`rounded px-3 py-1.5 font-medium ${subTab === "rules" ? "bg-teal-700 text-white" : "text-slate-700"}`}
          >
            <BookOpen className="inline h-3.5 w-3.5 mr-1" /> Quy tắc bệnh ({rules.length})
          </button>
          {hasPermission("audit:read") && (
            <button
              onClick={() => setSubTab("audit")}
              className={`rounded px-3 py-1.5 font-medium ${subTab === "audit" ? "bg-teal-700 text-white" : "text-slate-700"}`}
            >
              <ScrollText className="inline h-3.5 w-3.5 mr-1" /> Nhật ký kiểm toán
            </button>
          )}
        </div>
      </div>

      {statusMsg && <div className="rounded border border-emerald-300 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">{statusMsg}</div>}
      {error && <div className="rounded border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-800">{error}</div>}

      {subTab === "spatial" && (
        <div className="space-y-4">
          <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3 text-xs">
              <label className="flex items-center gap-1.5">
                <span className="font-semibold">Bán kính tìm kiếm (m):</span>
                <input
                  type="number"
                  value={distanceM}
                  onChange={(e) => setDistanceM(Number(e.target.value))}
                  className="w-24 rounded border border-slate-300 px-2 py-1"
                />
              </label>
              <Button size="sm" onClick={() => runSpatial(false)}>Chạy đối chiếu PostGIS</Button>
              {hasPermission("exposure:write") && (
                <Button size="sm" variant="outline" onClick={() => runSpatial(true)}>Lưu ứng viên chờ duyệt</Button>
              )}
            </div>
            {spatialRes && (
              <div className="text-xs text-slate-600">
                Quy tắc: <span className="font-mono font-semibold">{spatialRes.rule_version_code}</span> · Tồn lưu bề mặt: {spatialRes.environmental_persistence_hours} giờ
              </div>
            )}
          </Card>

          {spatialRes && (
            <div className="rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              {spatialRes.disclaimer}
            </div>
          )}

          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="p-4 lg:col-span-2 space-y-2.5">
              <h2 className="text-sm font-bold text-slate-900">
                Ứng viên phơi nhiễm không gian-thời gian ({spatialRes?.candidates?.length ?? 0})
              </h2>
              <div className="space-y-2.5 max-h-[500px] overflow-y-auto">
                {(spatialRes?.candidates || []).map((c: any, idx: number) => (
                  <div key={idx} className="rounded border border-slate-200 p-3 text-xs space-y-1.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900">
                        {c.source_case_code} ({c.source_label}) ↔ {c.target_person_code} ({c.target_label})
                      </span>
                      <Badge
                        className={
                          c.candidate_status === "previously_rejected"
                            ? "bg-red-100 text-red-800 border-red-300"
                            : c.candidate_status === "uncertain"
                            ? "bg-slate-100 text-slate-800 border-slate-300"
                            : "bg-amber-100 text-amber-800 border-amber-300"
                        }
                      >
                        {VERIFICATION_LABELS[c.candidate_status] || c.candidate_status}
                      </Badge>
                    </div>
                    <div className="text-slate-600">
                      Địa điểm: <span className="font-medium">{c.location_name}</span> · Khoảng cách: {c.distance_m}m
                      {c.sublocation_conflict && " · Khác phòng/khu vực phụ"}
                    </div>
                    <ul className="list-disc pl-4 text-slate-700 space-y-0.5">
                      {c.reasons.map((r: string, i: number) => (
                        <li key={i}>{r}</li>
                      ))}
                      {c.missing_information.map((m: string, i: number) => (
                        <li key={`m-${i}`} className="text-amber-800 font-medium">Thiếu thông tin: {m}</li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </Card>

            <Card className="p-4 space-y-2.5">
              <h2 className="text-sm font-bold text-slate-900">
                Cụm ca tiềm năng ({clustersRes?.clusters?.length ?? 0})
              </h2>
              <p className="text-[11px] text-slate-500">{clustersRes?.disclaimer}</p>
              <div className="space-y-2">
                {(clustersRes?.clusters || []).map((cl: any) => (
                  <div key={cl.cluster_id} className="rounded border border-slate-200 p-2.5 text-xs space-y-1">
                    <div className="font-semibold text-slate-900">{cl.title}</div>
                    <div className="text-slate-600">
                      Số ca liên quan: {cl.case_count} · Tham dự: {cl.participant_count}
                    </div>
                    <div className="font-mono text-[11px] text-teal-800">
                      {cl.case_codes.join(", ")}
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </div>
      )}

      {subTab === "rules" && (
        <div className="grid gap-4 md:grid-cols-2">
          {rules.map((r) => (
            <Card key={r.id} className="p-4 text-xs space-y-2.5">
              <div className="flex items-center justify-between">
                <div>
                  <div className="font-mono text-sm font-bold text-slate-900">{r.version_code}</div>
                  <div className="text-slate-500">{r.disease_name_vi}</div>
                </div>
                <Badge
                  className={
                    r.status === "approved"
                      ? "bg-emerald-100 text-emerald-800 border-emerald-300"
                      : r.status === "draft"
                      ? "bg-amber-100 text-amber-800 border-amber-300"
                      : "bg-slate-100 text-slate-600 border-slate-300"
                  }
                >
                  {r.status === "approved" ? "Đã phê duyệt (Vận hành)" : r.status === "draft" ? "Dự thảo (Chưa kích hoạt)" : "Đã thay thế"}
                </Badge>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 rounded bg-slate-50 p-2.5">
                <div>Cửa sổ điều tra nguồn: <b>{r.source_investigation_window_days} ngày</b></div>
                <div>Thời hạn theo dõi: <b>{r.followup_duration_days} ngày</b></div>
                <div>Ủ bệnh: <b>{r.incubation_min_days}–{r.incubation_max_days} ngày</b></div>
                <div>Tồn lưu bề mặt: <b>{r.environmental_persistence_hours} giờ</b></div>
              </div>
              <div>
                <div className="font-semibold text-slate-700 mb-1">Nguồn tài liệu tham chiếu:</div>
                <ul className="list-disc pl-4 text-slate-600 space-y-0.5">
                  {(r.source_references || []).map((s: any, idx: number) => (
                    <li key={idx}><b>[{s.code}]</b> {s.title}</li>
                  ))}
                </ul>
              </div>
              {r.status === "draft" && hasPermission("rule:approve") && (
                <Button size="sm" onClick={() => handleApproveRule(r.id)}>
                  <ShieldCheck className="h-3.5 w-3.5" /> Phê duyệt áp dụng vận hành
                </Button>
              )}
              {r.approved_at && (
                <div className="text-[11px] text-emerald-700 flex items-center gap-1">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Phê duyệt lúc {formatVnDateTime(r.approved_at)}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}

      {subTab === "audit" && (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2">Thời gian (VN)</th>
                <th className="px-3 py-2">Người thực hiện</th>
                <th className="px-3 py-2">Hành động</th>
                <th className="px-3 py-2">Đối tượng</th>
                <th className="px-3 py-2">Lý do / Chi tiết</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {auditLogs.map((l) => (
                <tr key={l.id}>
                  <td className="px-3 py-2 whitespace-nowrap">{formatVnDateTime(l.created_at)}</td>
                  <td className="px-3 py-2 font-mono">{l.actor_username || "-"}</td>
                  <td className="px-3 py-2">
                    <Badge className={l.action.includes("DENIED") ? "bg-red-100 text-red-800 border-red-300" : "bg-slate-100 text-slate-700 border-slate-300"}>
                      {l.action}
                    </Badge>
                  </td>
                  <td className="px-3 py-2 font-mono">{l.entity_type}</td>
                  <td className="px-3 py-2 text-slate-600 max-w-xs break-words">{l.reason || JSON.stringify(l.after_state || {})}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
