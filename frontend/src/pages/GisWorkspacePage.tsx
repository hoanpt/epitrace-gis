import { useEffect, useMemo, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import {
  Calendar,
  Check,
  HelpCircle,
  Layers,
  MapPin,
  Pause,
  Play,
  Plus,
  Search,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import {
  CLASSIFICATION_COLORS,
  CLASSIFICATION_LABELS,
  EXPOSURE_TYPE_LABELS,
  VERIFICATION_LABELS,
  formatVnDate,
  formatVnDateTime,
} from "@/lib/format";
import { Badge, Button, Card } from "@/components/ui/Primitives";

function getBasemapStyle(): any {
  const configured = import.meta.env.VITE_BASEMAP_STYLE_URL || "offline-grid";
  if (configured !== "offline-grid") {
    return configured;
  }
  // Zero-external-network privacy-safe default vector style for MapLibre GL JS
  return {
    version: 8,
    sources: {},
    layers: [
      {
        id: "bg",
        type: "background",
        paint: { "background-color": "#eef2f6" },
      },
    ],
  };
}

export function GisWorkspacePage() {
  const {
    diseases,
    outbreaks,
    areas,
    selectedOutbreakId,
    setSelectedOutbreakId,
    selectedAreaId,
    setSelectedAreaId,
    selectedPersonId,
    selectedCaseId,
    selectEntity,
    hasPermission,
  } = useApp();

  const [cases, setCases] = useState<any[]>([]);
  const [followups, setFollowups] = useState<any[]>([]);
  const [gisData, setGisData] = useState<any>(null);
  const [searchTerm, setSearchTerm] = useState("");
  const [listFilter, setListFilter] = useState<"all" | "cases" | "contacts">("all");
  const [selectedDiseaseId, setSelectedDiseaseId] = useState("");
  const [error, setError] = useState<string | null>(null);

  // Layer toggles
  const [layersVisible, setLayersVisible] = useState({
    case_locations: true,
    contact_locations: true,
    exposure_sites: true,
    event_locations: true,
    movement_paths: true,
    heatmap: false,
    administrative_boundaries: true,
  });

  // Time slider & playback (21-day window)
  const [timelineDayOffset, setTimelineDayOffset] = useState<number>(21);
  const [isPlaying, setIsPlaying] = useState(false);

  // Manual location selection mode
  const [pickLocationMode, setPickLocationMode] = useState(false);
  const [pickedCoords, setPickedCoords] = useState<{ lat: number; lon: number } | null>(null);
  const [newLocName, setNewLocName] = useState("");
  const [newLocType, setNewLocType] = useState("venue");
  const [mobilePanel, setMobilePanel] = useState<"list" | "map" | "detail">("map");

  // Right panel details
  const [personVisits, setPersonVisits] = useState<any[]>([]);
  const [personExposures, setPersonExposures] = useState<any[]>([]);
  const [caseDetail, setCaseDetail] = useState<any>(null);
  const [personTasks, setPersonTasks] = useState<any[]>([]);
  const [rejectReason, setRejectReason] = useState<Record<string, string>>({});

  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);

  const canAccessGis = hasPermission("gis:read");

  const loadWorkspace = async () => {
    if (!canAccessGis) {
      setError("Vai trò hiện tại không có quyền truy cập dữ liệu bản đồ GIS chi tiết.");
      return;
    }
    try {
      const params: Record<string, string> = {};
      if (selectedOutbreakId) params.outbreak_id = selectedOutbreakId;
      if (selectedDiseaseId) params.disease_id = selectedDiseaseId;
      if (selectedAreaId) params.administrative_area_id = selectedAreaId;

      const [cs, fus, gis, tks] = await Promise.all([
        api.getCases(params),
        api.getFollowups(selectedOutbreakId || undefined),
        api.getGisWorkspace(params),
        api.getTasks(selectedOutbreakId || undefined),
      ]);
      setCases(cs);
      setFollowups(fus);
      setGisData(gis);
      setPersonTasks(tks);
      setError(null);

      if (!selectedPersonId && cs.length > 0) {
        selectEntity(cs[0].person_id, cs[0].id);
      }
    } catch (e: any) {
      setError(e?.message || "Không thể tải không gian GIS.");
    }
  };

  useEffect(() => {
    loadWorkspace();
  }, [selectedOutbreakId, selectedDiseaseId, selectedAreaId]);

  // Load right-panel synchronized details
  useEffect(() => {
    if (!selectedPersonId || !canAccessGis) return;
    Promise.all([
      api.getLocationVisits(selectedPersonId),
      api.getExposures({ person_id: selectedPersonId }),
      selectedCaseId ? api.getCaseDetail(selectedCaseId).catch(() => null) : Promise.resolve(null),
    ]).then(([visits, exps, cDet]) => {
      setPersonVisits(visits);
      setPersonExposures(exps);
      setCaseDetail(cDet);
    });
  }, [selectedPersonId, selectedCaseId]);

  // Playback timer
  useEffect(() => {
    if (!isPlaying) return;
    const timer = setInterval(() => {
      setTimelineDayOffset((prev) => (prev >= 21 ? 0 : prev + 1));
    }, 900);
    return () => clearInterval(timer);
  }, [isPlaying]);

  // Initialize MapLibre GL JS
  useEffect(() => {
    if (!mapContainerRef.current || !canAccessGis) return;
    if (mapRef.current) return;

    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style: getBasemapStyle(),
      center: [108.2022, 16.0544],
      zoom: 11.8,
    });
    map.addControl(new maplibregl.NavigationControl(), "top-right");

    map.on("load", () => {
      const emptyFc = { type: "FeatureCollection", features: [] };
      for (const src of [
        "administrative_boundaries",
        "movement_paths",
        "case_locations",
        "contact_locations",
        "exposure_sites",
        "event_locations",
      ]) {
        map.addSource(src, { type: "geojson", data: emptyFc as any });
      }

      map.addLayer({
        id: "admin-fill",
        type: "fill",
        source: "administrative_boundaries",
        paint: { "fill-color": "#0f766e", "fill-opacity": 0.08 },
      });
      map.addLayer({
        id: "admin-line",
        type: "line",
        source: "administrative_boundaries",
        paint: { "line-color": "#0f766e", "line-width": 1.5, "line-dasharray": [3, 2] },
      });

      map.addLayer({
        id: "heatmap-layer",
        type: "heatmap",
        source: "case_locations",
        layout: { visibility: "none" },
        paint: {
          "heatmap-radius": 28,
          "heatmap-opacity": 0.65,
          "heatmap-color": [
            "interpolate",
            ["linear"],
            ["heatmap-density"],
            0,
            "rgba(15,118,110,0)",
            0.4,
            "#f59e0b",
            0.8,
            "#ea580c",
            1,
            "#dc2626",
          ],
        },
      });

      map.addLayer({
        id: "paths-reported",
        type: "line",
        source: "movement_paths",
        filter: ["==", ["get", "path_kind"], "reported"],
        paint: { "line-color": "#0f766e", "line-width": 2.5 },
      });
      map.addLayer({
        id: "paths-inferred",
        type: "line",
        source: "movement_paths",
        filter: ["==", ["get", "path_kind"], "inferred"],
        paint: { "line-color": "#7c3aed", "line-width": 2, "line-dasharray": [2, 2] },
      });

      map.addLayer({
        id: "contact-points",
        type: "circle",
        source: "contact_locations",
        paint: {
          "circle-radius": 5.5,
          "circle-color": "#0d9488",
          "circle-stroke-width": 1.5,
          "circle-stroke-color": "#ffffff",
        },
      });
      map.addLayer({
        id: "case-points",
        type: "circle",
        source: "case_locations",
        paint: {
          "circle-radius": 7.5,
          "circle-color": "#dc2626",
          "circle-stroke-width": 2,
          "circle-stroke-color": "#ffffff",
        },
      });
      map.addLayer({
        id: "exposure-points",
        type: "circle",
        source: "exposure_sites",
        paint: {
          "circle-radius": 6,
          "circle-color": "#ea580c",
          "circle-stroke-width": 1.5,
          "circle-stroke-color": "#fff7ed",
        },
      });
      map.addLayer({
        id: "event-points",
        type: "circle",
        source: "event_locations",
        paint: {
          "circle-radius": 8,
          "circle-color": "#4f46e5",
          "circle-stroke-width": 2,
          "circle-stroke-color": "#eef2ff",
        },
      });

      const handleFeatureClick = (e: maplibregl.MapLayerMouseEvent) => {
        const feat = e.features?.[0];
        if (!feat) return;
        const props: any = feat.properties || {};
        if (props.person_id) {
          selectEntity(props.person_id, props.case_id || null);
        }
        const coords = (feat.geometry as any).coordinates;
        new maplibregl.Popup()
          .setLngLat(coords)
          .setHTML(
            `<div class="text-xs font-sans">
              <div class="font-bold text-slate-900">${props.location_name || props.name || "Điểm GIS"}</div>
              ${props.person_label ? `<div>Đối tượng: ${props.person_label}</div>` : ""}
              ${props.sublocation_detail ? `<div>Khu vực phụ: ${props.sublocation_detail}</div>` : ""}
              ${props.is_inferred ? `<div class="text-purple-700 font-medium">Lộ trình suy diễn (cần kiểm chứng)</div>` : ""}
            </div>`
          )
          .addTo(map);
      };

      for (const layerId of ["case-points", "contact-points", "exposure-points", "event-points"]) {
        map.on("click", layerId, handleFeatureClick);
        map.on("mouseenter", layerId, () => (map.getCanvas().style.cursor = "pointer"));
        map.on("mouseleave", layerId, () => (map.getCanvas().style.cursor = ""));
      }
    });

    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [canAccessGis]);

  // Manual click coordinate selection handler
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const onMapClick = (e: maplibregl.MapMouseEvent) => {
      if (!pickLocationMode) return;
      setPickedCoords({ lat: Number(e.lngLat.lat.toFixed(6)), lon: Number(e.lngLat.lng.toFixed(6)) });
    };
    map.on("click", onMapClick);
    return () => {
      map.off("click", onMapClick);
    };
  }, [pickLocationMode]);

  // Update GeoJSON sources & visibility whenever gisData / layersVisible / timelineDayOffset changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !gisData || !map.isStyleLoaded()) return;

    const cutoffDate = new Date("2026-10-31T00:00:00+07:00");
    cutoffDate.setDate(cutoffDate.getDate() + timelineDayOffset);

    const filterByTime = (fc: any) => {
      if (!fc?.features) return fc;
      return {
        ...fc,
        features: fc.features.filter((f: any) => {
          const ts = f.properties?.arrived_at || f.properties?.exposure_start_at || f.properties?.start_at;
          if (!ts) return true;
          return new Date(ts) <= cutoffDate;
        }),
      };
    };

    const layers = gisData.layers;
    (map.getSource("administrative_boundaries") as maplibregl.GeoJSONSource)?.setData(layers.administrative_boundaries);
    (map.getSource("case_locations") as maplibregl.GeoJSONSource)?.setData(filterByTime(layers.case_locations));
    (map.getSource("contact_locations") as maplibregl.GeoJSONSource)?.setData(filterByTime(layers.contact_locations));
    (map.getSource("exposure_sites") as maplibregl.GeoJSONSource)?.setData(filterByTime(layers.exposure_sites));
    (map.getSource("event_locations") as maplibregl.GeoJSONSource)?.setData(filterByTime(layers.event_locations));
    (map.getSource("movement_paths") as maplibregl.GeoJSONSource)?.setData(layers.movement_paths);

    const vis = (b: boolean) => (b ? "visible" : "none");
    map.setLayoutProperty("case-points", "visibility", vis(layersVisible.case_locations));
    map.setLayoutProperty("contact-points", "visibility", vis(layersVisible.contact_locations));
    map.setLayoutProperty("exposure-points", "visibility", vis(layersVisible.exposure_sites));
    map.setLayoutProperty("event-points", "visibility", vis(layersVisible.event_locations));
    map.setLayoutProperty("paths-reported", "visibility", vis(layersVisible.movement_paths));
    map.setLayoutProperty("paths-inferred", "visibility", vis(layersVisible.movement_paths));
    map.setLayoutProperty("heatmap-layer", "visibility", vis(layersVisible.heatmap));
    map.setLayoutProperty("admin-fill", "visibility", vis(layersVisible.administrative_boundaries));
    map.setLayoutProperty("admin-line", "visibility", vis(layersVisible.administrative_boundaries));
  }, [gisData, layersVisible, timelineDayOffset]);

  useEffect(() => {
    if (mobilePanel === "map" && mapRef.current) {
      setTimeout(() => mapRef.current?.resize(), 50);
    }
  }, [mobilePanel]);

  const combinedDirectory = useMemo(() => {
    const items: Array<any> = [];
    if (listFilter !== "contacts") {
      for (const c of cases) {
        items.push({
          kind: "case",
          id: c.id,
          person_id: c.person_id,
          case_id: c.id,
          code: c.case_code,
          name: c.person_display_name,
          badge: CLASSIFICATION_LABELS[c.classification] || c.classification,
          badgeClass: CLASSIFICATION_COLORS[c.classification] || CLASSIFICATION_COLORS.suspected,
          subtext: `Khởi phát: ${formatVnDate(c.symptom_onset_at)}`,
        });
      }
    }
    if (listFilter !== "cases") {
      for (const f of followups) {
        items.push({
          kind: "contact",
          id: f.id,
          person_id: f.person_id,
          case_id: null,
          code: f.person_code,
          name: f.display_name,
          badge: f.escalation_flag ? "Có triệu chứng" : "Tiếp xúc",
          badgeClass: f.escalation_flag
            ? "bg-red-100 text-red-800 border-red-300"
            : CLASSIFICATION_COLORS.contact,
          subtext: `Hạn theo dõi: ${formatVnDate(f.monitoring_end_at)}`,
        });
      }
    }
    if (!searchTerm.trim()) return items;
    const q = searchTerm.toLowerCase();
    return items.filter((i) => `${i.code} ${i.name}`.toLowerCase().includes(q));
  }, [cases, followups, listFilter, searchTerm]);

  const handleVerifyExposure = async (exposureId: string, decision: "verified" | "rejected" | "uncertain") => {
    try {
      const reason = rejectReason[exposureId] || (decision === "rejected" ? "Không đủ bằng chứng phơi nhiễm gần" : undefined);
      await api.reviewExposure(exposureId, { decision, reason });
      const exps = await api.getExposures({ person_id: selectedPersonId || "" });
      setPersonExposures(exps);
      loadWorkspace();
    } catch (e: any) {
      setError(e?.message || "Lỗi thẩm định phơi nhiễm.");
    }
  };

  const handleSaveManualLocation = async () => {
    if (!pickedCoords || !newLocName.trim()) return;
    try {
      await api.createLocation({
        name: newLocName.trim(),
        location_type: newLocType,
        latitude: pickedCoords.lat,
        longitude: pickedCoords.lon,
        coordinate_accuracy: "exact_gps",
        provenance: "manual_map_selection",
      });
      setNewLocName("");
      setPickedCoords(null);
      setPickLocationMode(false);
      loadWorkspace();
    } catch (e: any) {
      setError(e?.message || "Không thể lưu địa điểm mới.");
    }
  };

  if (!canAccessGis) {
    return (
      <div className="p-6">
        <Card className="p-6 border-amber-300 bg-amber-50 text-sm text-amber-900">
          Tài khoản giám sát tổng hợp không được phép xem tọa độ chi tiết trên không gian GIS điều tra. Vui lòng dùng Bảng điều khiển tổng hợp.
        </Card>
      </div>
    );
  }

  return (
    <div className="flex min-h-[calc(100vh-110px)] lg:h-[calc(100vh-88px)] flex-col lg:flex-row lg:overflow-hidden">
      {/* MOBILE PANEL SWITCHER (< lg) */}
      <div className="flex border-b border-slate-200 bg-white p-1.5 gap-1 lg:hidden sticky top-0 z-20">
        {[
          { id: "list", label: `1. Danh sách (${combinedDirectory.length})` },
          { id: "map", label: "2. Bản đồ GIS" },
          { id: "detail", label: "3. Chi tiết" },
        ].map((p) => (
          <button
            key={p.id}
            type="button"
            onClick={() => setMobilePanel(p.id as any)}
            className={`flex-1 rounded-md py-2 px-2 text-xs font-semibold transition ${
              mobilePanel === p.id ? "bg-teal-700 text-white shadow-sm" : "bg-slate-100 text-slate-700"
            }`}
          >
            {p.label}
          </button>
        ))}
      </div>

      {/* LEFT PANEL: Filters + Cases & Contacts */}
      <aside
        className={`${
          mobilePanel === "list" ? "flex" : "hidden lg:flex"
        } w-full lg:w-80 border-r border-slate-200 bg-white flex-col shrink-0 max-h-[calc(100vh-160px)] lg:max-h-none`}
      >
        <div className="p-3 border-b border-slate-200 space-y-2">
          <div className="grid grid-cols-2 gap-2">
            <select
              value={selectedDiseaseId}
              onChange={(e) => setSelectedDiseaseId(e.target.value)}
              className="rounded border border-slate-300 px-2 py-1.5 text-xs"
            >
              <option value="">Tất cả bệnh</option>
              {diseases.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name_vi}
                </option>
              ))}
            </select>
            <select
              value={selectedAreaId}
              onChange={(e) => setSelectedAreaId(e.target.value)}
              className="rounded border border-slate-300 px-2 py-1.5 text-xs"
            >
              <option value="">Tất cả địa bàn</option>
              {areas.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
          </div>
          <select
            value={selectedOutbreakId}
            onChange={(e) => setSelectedOutbreakId(e.target.value)}
            className="w-full rounded border border-slate-300 px-2 py-1.5 text-xs"
          >
            <option value="">Tất cả ổ dịch</option>
            {outbreaks.map((ob) => (
              <option key={ob.id} value={ob.id}>
                {ob.name}
              </option>
            ))}
          </select>

          <div className="relative">
            <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              placeholder="Tìm mã ca, người tiếp xúc..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full rounded border border-slate-300 pl-8 pr-2 py-1.5 text-xs"
            />
          </div>

          <div className="flex gap-1 text-xs">
            {[
              { id: "all", label: "Tất cả" },
              { id: "cases", label: `Ca bệnh (${cases.length})` },
              { id: "contacts", label: `Tiếp xúc (${followups.length})` },
            ].map((t) => (
              <button
                key={t.id}
                onClick={() => setListFilter(t.id as any)}
                className={`flex-1 rounded px-2 py-1 font-medium ${
                  listFilter === t.id ? "bg-teal-700 text-white" : "bg-slate-100 text-slate-700"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex-1 overflow-y-auto divide-y divide-slate-100">
          {combinedDirectory.map((item) => {
            const active = selectedPersonId === item.person_id;
            return (
              <button
                key={`${item.kind}-${item.id}`}
                onClick={() => {
                  selectEntity(item.person_id, item.case_id);
                  setMobilePanel("detail");
                }}
                className={`w-full px-3 py-2.5 text-left transition hover:bg-slate-50 ${
                  active ? "bg-teal-50 border-l-4 border-teal-700" : ""
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-slate-900">{item.code}</span>
                  <Badge className={item.badgeClass}>{item.badge}</Badge>
                </div>
                <div className="mt-0.5 text-xs font-medium text-slate-800 truncate">{item.name}</div>
                <div className="mt-0.5 text-[11px] text-slate-500">{item.subtext}</div>
              </button>
            );
          })}
        </div>
      </aside>

      {/* CENTER PANEL: Interactive Map + Layer Switcher + Time Slider + Manual Location Selection */}
      <main
        className={`${
          mobilePanel === "map" ? "flex" : "hidden lg:flex"
        } relative flex-1 flex-col bg-slate-100 min-h-[calc(100vh-165px)] lg:min-h-0`}
      >
        {error && (
          <div className="bg-red-50 border-b border-red-200 px-3 py-1.5 text-xs text-red-700">{error}</div>
        )}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-white px-3 py-2 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 font-semibold text-slate-700">
              <Layers className="h-3.5 w-3.5 text-teal-700" /> Lớp bản đồ:
            </span>
            {[
              ["case_locations", "Ca bệnh"],
              ["contact_locations", "Tiếp xúc"],
              ["exposure_sites", "Điểm phơi nhiễm"],
              ["event_locations", "Sự kiện"],
              ["movement_paths", "Chuỗi di chuyển"],
              ["heatmap", "Bản đồ nhiệt"],
              ["administrative_boundaries", "Ranh giới"],
            ].map(([key, label]) => (
              <label key={key} className="inline-flex items-center gap-1 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={(layersVisible as any)[key]}
                  onChange={(e) => setLayersVisible((p) => ({ ...p, [key]: e.target.checked }))}
                  className="rounded text-teal-700"
                />
                <span>{label}</span>
              </label>
            ))}
          </div>

          {hasPermission("gis:write") && (
            <Button
              size="sm"
              variant={pickLocationMode ? "danger" : "outline"}
              onClick={() => {
                setPickLocationMode((v) => !v);
                setPickedCoords(null);
              }}
            >
              <MapPin className="h-3.5 w-3.5" />
              {pickLocationMode ? "Hủy chọn tọa độ" : "Chọn điểm thủ công"}
            </Button>
          )}
        </div>

        <div className="relative flex-1 min-h-[360px]">
          <div ref={mapContainerRef} className="absolute inset-0" />

          {/* Manual location creation overlay */}
          {pickLocationMode && (
            <div className="absolute left-3 top-3 z-10 w-72 max-w-[calc(100vw-24px)] rounded-lg border border-teal-300 bg-white/95 p-3 shadow-md text-xs space-y-2">
              <div className="font-bold text-teal-900">Chọn vị trí trực tiếp trên bản đồ</div>
              <div className="text-slate-600">
                Nhấp lên bản đồ để lấy tọa độ (không gửi địa chỉ ra dịch vụ bên ngoài).
              </div>
              {pickedCoords && (
                <div className="font-mono text-[11px] bg-slate-100 p-1.5 rounded">
                  Vĩ độ: {pickedCoords.lat} · Kinh độ: {pickedCoords.lon}
                </div>
              )}
              <input
                type="text"
                placeholder="Tên địa điểm hư cấu..."
                value={newLocName}
                onChange={(e) => setNewLocName(e.target.value)}
                className="w-full rounded border border-slate-300 px-2 py-1"
              />
              <select
                value={newLocType}
                onChange={(e) => setNewLocType(e.target.value)}
                className="w-full rounded border border-slate-300 px-2 py-1"
              >
                <option value="venue">Điểm công cộng / Dịch vụ</option>
                <option value="clinic">Phòng khám / Y tế</option>
                <option value="workplace">Nơi làm việc</option>
                <option value="residence">Nơi ở</option>
              </select>
              <Button size="sm" className="w-full" disabled={!pickedCoords || !newLocName.trim()} onClick={handleSaveManualLocation}>
                <Plus className="h-3.5 w-3.5" /> Lưu địa điểm nội bộ
              </Button>
            </div>
          )}

          {/* Map Legend */}
          <div className="absolute bottom-3 left-3 z-10 max-w-[calc(100%-24px)] rounded-md border border-slate-200 bg-white/95 px-2.5 py-1.5 text-[10px] sm:text-[11px] shadow-sm space-y-1">
            <div className="font-semibold text-slate-800">Chú giải GIS</div>
            <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
              <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-red-600 inline-block" /> Ca bệnh</span>
              <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-teal-600 inline-block" /> Tiếp xúc</span>
              <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-orange-600 inline-block" /> Phơi nhiễm</span>
              <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-indigo-600 inline-block" /> Sự kiện</span>
            </div>
            <div className="flex flex-wrap items-center gap-3 text-slate-600">
              <span>━━ Lộ trình báo cáo</span>
              <span className="text-purple-700">┈┈ Lộ trình suy diễn</span>
            </div>
          </div>
        </div>

        {/* Time Slider & Playback */}
        <div className="border-t border-slate-200 bg-white px-3 sm:px-4 py-2 flex flex-wrap items-center gap-2 sm:gap-3 text-xs">
          <Button size="sm" variant="outline" onClick={() => setIsPlaying((p) => !p)}>
            {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
            {isPlaying ? "Tạm dừng" : "Phát dòng thời gian"}
          </Button>
          <Calendar className="h-4 w-4 text-slate-500" />
          <input
            type="range"
            min={0}
            max={21}
            value={timelineDayOffset}
            onChange={(e) => setTimelineDayOffset(Number(e.target.value))}
            className="flex-1 accent-teal-700"
          />
          <span className="font-mono text-slate-700">Ngày +{timelineDayOffset}/21</span>
        </div>
      </main>

      {/* RIGHT PANEL: Synchronized Details + Timeline + Exposures + Verification */}
      <aside
        className={`${
          mobilePanel === "detail" ? "block" : "hidden lg:block"
        } w-full lg:w-96 border-l border-slate-200 bg-white overflow-y-auto p-3.5 space-y-4 shrink-0`}
      >
        {!selectedPersonId ? (
          <div className="text-xs text-slate-500">Chọn một ca bệnh hoặc người tiếp xúc từ danh sách hoặc bản đồ.</div>
        ) : (
          <>
            <div className="border-b border-slate-200 pb-3">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-teal-700">
                Hồ sơ đang chọn (Đồng bộ GIS · Đồ thị)
              </div>
              {caseDetail?.case ? (
                <div className="mt-1">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-sm font-bold">{caseDetail.case.case_code}</span>
                    <Badge className={CLASSIFICATION_COLORS[caseDetail.case.classification]}>
                      {CLASSIFICATION_LABELS[caseDetail.case.classification]}
                    </Badge>
                  </div>
                  <div className="text-sm font-semibold text-slate-900 mt-0.5">
                    {caseDetail.case.person_display_name}
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    Khởi phát: {formatVnDateTime(caseDetail.case.symptom_onset_at)}
                  </div>
                  {caseDetail.case.converted_from_followup_id && (
                    <Badge className="mt-1.5 bg-purple-100 text-purple-800 border-purple-300">
                      Chuyển đổi từ người tiếp xúc
                    </Badge>
                  )}
                </div>
              ) : (
                <div className="mt-1 text-sm font-semibold text-slate-900">
                  Hồ sơ tiếp xúc ({followups.find((f) => f.person_id === selectedPersonId)?.person_code || selectedPersonId})
                </div>
              )}
            </div>

            {/* Investigation Timeline */}
            <div>
              <h3 className="text-xs font-bold text-slate-800 uppercase tracking-wide mb-2">
                Dòng thời gian di chuyển ({personVisits.length})
              </h3>
              <div className="space-y-2 max-h-48 overflow-y-auto">
                {personVisits.length === 0 && <div className="text-xs text-slate-500">Chưa ghi nhận lượt di chuyển.</div>}
                {personVisits.map((v) => (
                  <div key={v.id} className="rounded border border-slate-200 p-2 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-slate-900">{v.location_name}</span>
                      <Badge className={v.is_inferred ? "bg-purple-100 text-purple-800 border-purple-300" : "bg-teal-50 text-teal-800 border-teal-200"}>
                        {v.is_inferred ? "Suy diễn" : "Báo cáo"}
                      </Badge>
                    </div>
                    {v.sublocation_detail && <div className="text-slate-600">Khu vực: {v.sublocation_detail}</div>}
                    <div className="text-[11px] text-slate-500 mt-0.5">
                      {formatVnDateTime(v.arrived_at)} · Độ chính xác: {v.time_precision}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Exposure Records & Human Verification Actions */}
            <div>
              <h3 className="text-xs font-bold text-slate-800 uppercase tracking-wide mb-2">
                Quan hệ phơi nhiễm &amp; Thẩm định ({personExposures.length})
              </h3>
              <div className="space-y-2.5">
                {personExposures.length === 0 && <div className="text-xs text-slate-500">Chưa có quan hệ phơi nhiễm.</div>}
                {personExposures.map((exp) => (
                  <div key={exp.id} className="rounded border border-slate-200 p-2.5 text-xs space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900">
                        {EXPOSURE_TYPE_LABELS[exp.exposure_type] || exp.exposure_type}
                      </span>
                      <Badge
                        className={
                          exp.verification_status === "verified"
                            ? "bg-emerald-100 text-emerald-800 border-emerald-300"
                            : exp.verification_status === "rejected"
                            ? "bg-red-100 text-red-800 border-red-300"
                            : "bg-amber-100 text-amber-800 border-amber-300"
                        }
                      >
                        {VERIFICATION_LABELS[exp.verification_status] || exp.verification_status}
                      </Badge>
                    </div>
                    <div className="text-slate-600">
                      Nguồn: {exp.source_label || "Chưa rõ nguồn"} → {exp.target_label}
                    </div>
                    {exp.location_name && <div className="text-slate-500">Địa điểm: {exp.location_name}</div>}
                    {exp.rejection_reason && (
                      <div className="text-red-700 bg-red-50 p-1.5 rounded">Lý do từ chối: {exp.rejection_reason}</div>
                    )}

                    {hasPermission("exposure:verify") && exp.verification_status !== "verified" && (
                      <div className="pt-1.5 border-t border-slate-100 space-y-1.5">
                        <input
                          type="text"
                          placeholder="Lý do nếu từ chối..."
                          value={rejectReason[exp.id] || ""}
                          onChange={(e) => setRejectReason((p) => ({ ...p, [exp.id]: e.target.value }))}
                          className="w-full rounded border border-slate-300 px-2 py-1 text-[11px]"
                        />
                        <div className="flex gap-1.5">
                          <Button size="sm" className="flex-1" onClick={() => handleVerifyExposure(exp.id, "verified")}>
                            <Check className="h-3 w-3" /> Xác minh
                          </Button>
                          <Button size="sm" variant="outline" onClick={() => handleVerifyExposure(exp.id, "uncertain")}>
                            <HelpCircle className="h-3 w-3" /> Chưa rõ
                          </Button>
                          <Button size="sm" variant="danger" onClick={() => handleVerifyExposure(exp.id, "rejected")}>
                            <X className="h-3 w-3" /> Từ chối
                          </Button>
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>

            {/* Assigned Tasks */}
            <div>
              <h3 className="text-xs font-bold text-slate-800 uppercase tracking-wide mb-2">
                Nhiệm vụ liên quan
              </h3>
              <div className="space-y-1.5">
                {personTasks
                  .filter((t) => !t.related_person_id || t.related_person_id === selectedPersonId)
                  .slice(0, 4)
                  .map((t) => (
                    <div key={t.id} className="rounded border border-slate-200 p-2 text-xs">
                      <div className="font-semibold text-slate-800">{t.title}</div>
                      <div className="text-[11px] text-slate-500">Hạn: {formatVnDateTime(t.due_at)}</div>
                    </div>
                  ))}
              </div>
            </div>
          </>
        )}
      </aside>
    </div>
  );
}
