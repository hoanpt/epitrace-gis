import React, { useEffect, useState } from "react";
import { ClipboardList, FlaskConical, UserPlus, Users, AlertTriangle } from "lucide-react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import {
  CLASSIFICATION_COLORS,
  CLASSIFICATION_LABELS,
  FOLLOWUP_STATUS_LABELS,
  formatVnDate,
  formatVnDateTime,
} from "@/lib/format";
import { Badge, Button, Card } from "@/components/ui/Primitives";

export function CasesFollowupPage() {
  const { selectedOutbreakId, selectedCaseId, selectEntity, hasPermission } = useApp();
  const [tab, setTab] = useState<"cases" | "followups" | "duplicates">("cases");
  const [cases, setCases] = useState<any[]>([]);
  const [followups, setFollowups] = useState<any[]>([]);
  const [duplicates, setDuplicates] = useState<any[]>([]);
  const [activeCase, setActiveCase] = useState<any>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Forms
  const [newClass, setNewClass] = useState("confirmed");
  const [classReason, setClassReason] = useState("");
  const [labCode, setLabCode] = useState("");
  const [labResult, setLabResult] = useState("positive");
  const [ctVal, setCtVal] = useState("24.5");
  const [invNotes, setInvNotes] = useState("");
  const [unkSource, setUnkSource] = useState(false);

  // Daily monitoring modal inline
  const [monitoringTarget, setMonitoringTarget] = useState<string | null>(null);
  const [tempC, setTempC] = useState("36.8");
  const [hasSym, setHasSym] = useState(false);
  const [symNotes, setSymNotes] = useState("");

  const loadAll = async () => {
    try {
      const [cs, fus, dups] = await Promise.all([
        api.getCases(selectedOutbreakId ? { outbreak_id: selectedOutbreakId } : undefined).catch(() => []),
        api.getFollowups(selectedOutbreakId || undefined).catch(() => []),
        api.getDuplicateCandidates().catch(() => []),
      ]);
      setCases(cs);
      setFollowups(fus);
      setDuplicates(dups);
      const targetId = selectedCaseId || cs[0]?.id;
      if (targetId) {
        const det = await api.getCaseDetail(targetId).catch(() => null);
        setActiveCase(det);
      }
      setError(null);
    } catch (e: any) {
      setError(e?.message || "Lỗi tải dữ liệu.");
    }
  };

  useEffect(() => {
    loadAll();
  }, [selectedOutbreakId]);

  const openCase = async (c: any) => {
    selectEntity(c.person_id, c.id);
    const det = await api.getCaseDetail(c.id).catch(() => null);
    setActiveCase(det);
  };

  const handleUpdateClass = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCase?.case?.id) return;
    try {
      await api.updateCaseClassification(activeCase.case.id, {
        classification: newClass,
        reason: classReason || "Cập nhật phân loại theo kết quả điều tra",
      });
      setClassReason("");
      setStatusMsg("Đã cập nhật phân loại ca bệnh và lưu lịch sử phiên bản quy tắc.");
      loadAll();
    } catch (err: any) {
      setError(err?.message);
    }
  };

  const handleAddLab = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCase?.case?.id || !labCode.trim()) return;
    try {
      await api.addLabResult(activeCase.case.id, {
        sample_code: labCode.trim(),
        sample_type: "Dịch nốt phỏng",
        test_method: "Real-time PCR MPXV",
        result: labResult,
        ct_value: labResult === "positive" ? Number(ctVal) : null,
        collected_at: new Date().toISOString(),
        lab_name: "Phòng xét nghiệm CDC (DEMO)",
      });
      setLabCode("");
      setStatusMsg("Đã ghi nhận kết quả xét nghiệm mới.");
      loadAll();
    } catch (err: any) {
      setError(err?.message);
    }
  };

  const handleSaveInvestigation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCase?.case?.id) return;
    try {
      await api.addInvestigation(activeCase.case.id, {
        symptoms: { fever: true },
        clinical_notes: invNotes,
        unknown_source_flag: unkSource,
        source_investigation_notes: invNotes,
        completeness_status: unkSource ? "in_progress" : "completed",
      });
      setInvNotes("");
      setStatusMsg("Đã lưu phiếu điều tra dịch tễ.");
      loadAll();
    } catch (err: any) {
      setError(err?.message);
    }
  };

  const handleSubmitMonitoring = async (followupId: string) => {
    try {
      await api.addDailyMonitoring(followupId, {
        monitoring_date: new Date().toISOString().slice(0, 10),
        contacted_successfully: true,
        method: "phone",
        has_symptoms: hasSym,
        temperature_c: Number(tempC),
        symptoms_list: hasSym ? ["Sốt / Phát ban nghi ngờ"] : [],
        notes: symNotes,
      });
      setMonitoringTarget(null);
      setSymNotes("");
      setStatusMsg("Đã ghi nhận nhật ký theo dõi 21 ngày.");
      loadAll();
    } catch (err: any) {
      setError(err?.message);
    }
  };

  const handleConvert = async (followupId: string) => {
    try {
      const res = await api.convertToCase(followupId, {
        classification: "suspected",
        notes: "Chuyển đổi từ người tiếp xúc (giữ nguyên mọi quan hệ phơi nhiễm cũ)",
      });
      setStatusMsg(`Đã chuyển đổi thành ca bệnh ${res.case_code} và bảo toàn toàn bộ liên kết cũ.`);
      loadAll();
    } catch (err: any) {
      setError(err?.message);
    }
  };

  return (
    <div className="p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Quản lý Ca bệnh, Điều tra &amp; Theo dõi 21 ngày</h1>
          <p className="text-xs text-slate-500">
            Tách biệt danh tính cá nhân với đợt bệnh; bảo toàn lịch sử phân loại và quan hệ phơi nhiễm khi chuyển đổi.
          </p>
        </div>

        <div className="flex gap-1.5 rounded-lg border border-slate-200 bg-white p-1 text-xs">
          <button
            onClick={() => setTab("cases")}
            className={`rounded px-3 py-1.5 font-medium ${tab === "cases" ? "bg-teal-700 text-white" : "text-slate-700"}`}
          >
            <ClipboardList className="inline h-3.5 w-3.5 mr-1" /> Ca bệnh ({cases.length})
          </button>
          <button
            onClick={() => setTab("followups")}
            className={`rounded px-3 py-1.5 font-medium ${tab === "followups" ? "bg-teal-700 text-white" : "text-slate-700"}`}
          >
            <Users className="inline h-3.5 w-3.5 mr-1" /> Theo dõi tiếp xúc ({followups.length})
          </button>
          <button
            onClick={() => setTab("duplicates")}
            className={`rounded px-3 py-1.5 font-medium ${tab === "duplicates" ? "bg-teal-700 text-white" : "text-slate-700"}`}
          >
            <AlertTriangle className="inline h-3.5 w-3.5 mr-1" /> Trùng lặp ({duplicates.length})
          </button>
        </div>
      </div>

      {statusMsg && <div className="rounded border border-emerald-300 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">{statusMsg}</div>}
      {error && <div className="rounded border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-800">{error}</div>}

      {tab === "cases" && (
        <div className="grid gap-4 lg:grid-cols-12">
          <Card className="lg:col-span-5 overflow-hidden">
            <div className="border-b border-slate-200 bg-slate-50 px-4 py-2.5 text-xs font-bold text-slate-700">
              Danh sách đợt ca bệnh
            </div>
            <div className="divide-y divide-slate-100 max-h-[600px] overflow-y-auto">
              {cases.map((c) => (
                <button
                  key={c.id}
                  onClick={() => openCase(c)}
                  className={`w-full px-4 py-3 text-left hover:bg-slate-50 ${
                    activeCase?.case?.id === c.id ? "bg-teal-50 border-l-4 border-teal-700" : ""
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-bold">{c.case_code}</span>
                    <Badge className={CLASSIFICATION_COLORS[c.classification]}>
                      {CLASSIFICATION_LABELS[c.classification]}
                    </Badge>
                  </div>
                  <div className="mt-1 text-sm font-semibold text-slate-900">{c.person_display_name}</div>
                  <div className="mt-0.5 text-[11px] text-slate-500">
                    Khởi phát: {formatVnDate(c.symptom_onset_at)} · Mã cá nhân: {c.person_code}
                  </div>
                </button>
              ))}
            </div>
          </Card>

          <div className="lg:col-span-7 space-y-4">
            {!activeCase ? (
              <Card className="p-6 text-xs text-slate-500">Chọn một ca bệnh để xem phiếu điều tra và xét nghiệm.</Card>
            ) : (
              <>
                <Card className="p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="font-mono text-sm font-bold text-teal-800">
                        {activeCase.case.case_code} · {activeCase.case.person_display_name}
                      </div>
                      <div className="text-xs text-slate-500">
                        Thời kỳ lây nhiễm: {formatVnDate(activeCase.case.infectious_start_at)} →{" "}
                        {formatVnDate(activeCase.case.infectious_end_at)}
                      </div>
                    </div>
                    <Badge className={CLASSIFICATION_COLORS[activeCase.case.classification]}>
                      {CLASSIFICATION_LABELS[activeCase.case.classification]}
                    </Badge>
                  </div>

                  {hasPermission("case:write") && (
                    <form onSubmit={handleUpdateClass} className="grid gap-2 border-t border-slate-100 pt-3 sm:grid-cols-3">
                      <select
                        value={newClass}
                        onChange={(e) => setNewClass(e.target.value)}
                        className="rounded border border-slate-300 px-2 py-1.5 text-xs"
                      >
                        <option value="suspected">Ca nghi ngờ</option>
                        <option value="probable">Ca có thể</option>
                        <option value="confirmed">Ca xác định</option>
                        <option value="discarded">Loại trừ</option>
                      </select>
                      <input
                        type="text"
                        placeholder="Lý do thay đổi phân loại..."
                        value={classReason}
                        onChange={(e) => setClassReason(e.target.value)}
                        className="rounded border border-slate-300 px-2 py-1.5 text-xs"
                      />
                      <Button type="submit" size="sm">Cập nhật phân loại</Button>
                    </form>
                  )}

                  <div className="text-xs">
                    <div className="font-semibold text-slate-700 mb-1">Lịch sử phân loại (bảo toàn phiên bản quy tắc):</div>
                    <div className="space-y-1">
                      {(activeCase.case.classification_history || []).map((h: any, i: number) => (
                        <div key={i} className="rounded bg-slate-50 px-2.5 py-1.5 text-[11px] text-slate-600">
                          <span className="font-semibold">{CLASSIFICATION_LABELS[h.classification] || h.classification}</span> — {h.changed_at} ({h.changed_by}): {h.reason}
                        </div>
                      ))}
                    </div>
                  </div>
                </Card>

                <Card className="p-4 space-y-3">
                  <div className="font-bold text-sm text-slate-900">Phiếu điều tra dịch tễ ({activeCase.investigations.length})</div>
                  {activeCase.investigations.map((inv: any) => (
                    <div key={inv.id} className="rounded border border-slate-200 p-2.5 text-xs space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold">Ngày điều tra: {formatVnDateTime(inv.investigation_date)}</span>
                        {inv.unknown_source_flag && (
                          <Badge className="bg-amber-100 text-amber-800 border-amber-300">Chưa rõ nguồn lây</Badge>
                        )}
                      </div>
                      <p className="text-slate-600">{inv.source_investigation_notes || inv.clinical_notes}</p>
                    </div>
                  ))}
                  {hasPermission("case:write") && (
                    <form onSubmit={handleSaveInvestigation} className="space-y-2 border-t border-slate-100 pt-2">
                      <textarea
                        rows={2}
                        placeholder="Ghi chú điều tra nguồn lây 21 ngày..."
                        value={invNotes}
                        onChange={(e) => setInvNotes(e.target.value)}
                        className="w-full rounded border border-slate-300 p-2 text-xs"
                      />
                      <div className="flex items-center justify-between">
                        <label className="inline-flex items-center gap-1.5 text-xs">
                          <input type="checkbox" checked={unkSource} onChange={(e) => setUnkSource(e.target.checked)} />
                          Đánh dấu ca chưa rõ nguồn lây
                        </label>
                        <Button type="submit" size="sm">Lưu phiếu điều tra</Button>
                      </div>
                    </form>
                  )}
                </Card>

                <Card className="p-4 space-y-3">
                  <div className="flex items-center gap-1.5 font-bold text-sm text-slate-900">
                    <FlaskConical className="h-4 w-4 text-teal-700" /> Kết quả xét nghiệm ({activeCase.lab_results.length})
                  </div>
                  {activeCase.lab_results.map((lab: any) => (
                    <div key={lab.id} className="flex items-center justify-between rounded border border-slate-200 p-2.5 text-xs">
                      <div>
                        <div className="font-mono font-semibold">{lab.sample_code} · {lab.test_method}</div>
                        <div className="text-slate-500">{lab.lab_name} · Lấy mẫu: {formatVnDateTime(lab.collected_at)}</div>
                      </div>
                      <Badge className={lab.result === "positive" ? "bg-red-100 text-red-800 border-red-300" : "bg-slate-100 text-slate-700 border-slate-300"}>
                        {lab.result === "positive" ? `Dương tính (Ct: ${lab.ct_value ?? "-"})` : lab.result}
                      </Badge>
                    </div>
                  ))}
                  {hasPermission("lab:write") && (
                    <form onSubmit={handleAddLab} className="grid gap-2 border-t border-slate-100 pt-2 sm:grid-cols-4">
                      <input
                        type="text"
                        placeholder="Mã mẫu (VD: XN-999)"
                        value={labCode}
                        onChange={(e) => setLabCode(e.target.value)}
                        className="rounded border border-slate-300 px-2 py-1.5 text-xs"
                      />
                      <select value={labResult} onChange={(e) => setLabResult(e.target.value)} className="rounded border border-slate-300 px-2 py-1.5 text-xs">
                        <option value="positive">Dương tính</option>
                        <option value="negative">Âm tính</option>
                        <option value="inconclusive">Chưa xác định</option>
                      </select>
                      <input
                        type="text"
                        placeholder="Ct value"
                        value={ctVal}
                        onChange={(e) => setCtVal(e.target.value)}
                        className="rounded border border-slate-300 px-2 py-1.5 text-xs"
                      />
                      <Button type="submit" size="sm">Lưu kết quả PCR</Button>
                    </form>
                  )}
                </Card>
              </>
            )}
          </div>
        </div>
      )}

      {tab === "followups" && (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-4 py-2.5">Mã / Đối tượng</th>
                <th className="px-4 py-2.5">Trạng thái</th>
                <th className="px-4 py-2.5">Phơi nhiễm cuối</th>
                <th className="px-4 py-2.5">Hạn theo dõi (21 ngày)</th>
                <th className="px-4 py-2.5">Triệu chứng</th>
                <th className="px-4 py-2.5">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {followups.map((f) => (
                <React.Fragment key={f.id}>
                  <tr className="hover:bg-slate-50">
                    <td className="px-4 py-2.5">
                      <div className="font-mono font-semibold">{f.person_code}</div>
                      <div className="text-slate-600">{f.display_name}</div>
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge className={f.monitoring_status === "converted_to_case" ? "bg-purple-100 text-purple-800 border-purple-300" : "bg-teal-50 text-teal-800 border-teal-200"}>
                        {FOLLOWUP_STATUS_LABELS[f.monitoring_status] || f.monitoring_status}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5">{formatVnDateTime(f.last_exposure_at)}</td>
                    <td className="px-4 py-2.5 font-medium">{formatVnDateTime(f.monitoring_end_at)}</td>
                    <td className="px-4 py-2.5">
                      {f.escalation_flag ? (
                        <Badge className="bg-red-100 text-red-800 border-red-300">Có triệu chứng (Leo thang)</Badge>
                      ) : (
                        <span className="text-slate-500">Bình thường ({f.daily_logs_count} lượt)</span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 space-x-1.5 whitespace-nowrap">
                      {hasPermission("followup:write") && f.monitoring_status === "active" && (
                        <Button size="sm" variant="outline" onClick={() => setMonitoringTarget(f.id)}>
                          Ghi nhận ngày
                        </Button>
                      )}
                      {hasPermission("case:write") && f.monitoring_status !== "converted_to_case" && (
                        <Button size="sm" variant="secondary" onClick={() => handleConvert(f.id)}>
                          <UserPlus className="h-3 w-3" /> Chuyển thành ca
                        </Button>
                      )}
                    </td>
                  </tr>
                  {monitoringTarget === f.id && (
                    <tr className="bg-teal-50/60">
                      <td colSpan={6} className="px-4 py-3">
                        <div className="flex flex-wrap items-center gap-3">
                          <label className="flex items-center gap-1">
                            Nhiệt độ (°C):
                            <input type="text" value={tempC} onChange={(e) => setTempC(e.target.value)} className="w-16 rounded border border-slate-300 px-2 py-1" />
                          </label>
                          <label className="flex items-center gap-1">
                            <input type="checkbox" checked={hasSym} onChange={(e) => setHasSym(e.target.checked)} />
                            Có triệu chứng nghi ngờ
                          </label>
                          <input
                            type="text"
                            placeholder="Ghi chú theo dõi..."
                            value={symNotes}
                            onChange={(e) => setSymNotes(e.target.value)}
                            className="flex-1 rounded border border-slate-300 px-2 py-1"
                          />
                          <Button size="sm" onClick={() => handleSubmitMonitoring(f.id)}>Lưu theo dõi</Button>
                          <Button size="sm" variant="ghost" onClick={() => setMonitoringTarget(null)}>Đóng</Button>
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {tab === "duplicates" && (
        <div className="grid gap-3 md:grid-cols-2">
          {duplicates.map((d, idx) => (
            <Card key={idx} className="p-4 text-xs space-y-2">
              <div className="font-bold text-amber-800">Ứng viên trùng lặp #{idx + 1}</div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <div className="rounded bg-slate-50 p-2">
                  <div className="font-mono font-semibold">{d.candidate.person_code}</div>
                  <div>{d.candidate.display_name}</div>
                  <div className="text-slate-500">Năm sinh: {d.candidate.birth_year}</div>
                </div>
                {d.matched_with && (
                  <div className="rounded bg-slate-50 p-2">
                    <div className="font-mono font-semibold">{d.matched_with.person_code}</div>
                    <div>{d.matched_with.display_name}</div>
                    <div className="text-slate-500">Năm sinh: {d.matched_with.birth_year}</div>
                  </div>
                )}
              </div>
              <div className="text-slate-600">{d.reason}</div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
