export const CLASSIFICATION_LABELS: Record<string, string> = {
  confirmed: "Ca xác định",
  probable: "Ca có thể",
  suspected: "Ca nghi ngờ",
  discarded: "Đã loại trừ",
  contact: "Người tiếp xúc",
  event: "Sự kiện chung",
};

export const CLASSIFICATION_COLORS: Record<string, string> = {
  confirmed: "bg-red-100 text-red-800 border-red-300",
  probable: "bg-orange-100 text-orange-800 border-orange-300",
  suspected: "bg-amber-100 text-amber-800 border-amber-300",
  discarded: "bg-slate-100 text-slate-700 border-slate-300",
  contact: "bg-teal-100 text-teal-800 border-teal-300",
  event: "bg-indigo-100 text-indigo-800 border-indigo-300",
};

export const VERIFICATION_LABELS: Record<string, string> = {
  verified: "Đã xác minh",
  pending_review: "Chờ thẩm định",
  uncertain: "Chưa chắc chắn",
  rejected: "Đã từ chối",
  previously_rejected: "Đã từ chối trước đó",
  hypothesized: "Giả thuyết",
  unknown_direction: "Chưa rõ chiều",
};

export const FOLLOWUP_STATUS_LABELS: Record<string, string> = {
  active: "Đang theo dõi (21 ngày)",
  completed: "Hoàn tất theo dõi",
  lost_to_followup: "Mất dấu theo dõi",
  converted_to_case: "Đã chuyển thành ca bệnh",
  cancelled: "Đã hủy",
};

export const EXPOSURE_TYPE_LABELS: Record<string, string> = {
  direct_physical: "Tiếp xúc vật lý trực tiếp",
  indirect_fomite: "Tiếp xúc vật dụng ô nhiễm",
  face_to_face: "Tiếp xúc mặt đối mặt kéo dài",
  healthcare_exposure: "Phơi nhiễm nghề nghiệp/y tế",
  vertical: "Lây truyền dọc",
  shared_event: "Tham gia sự kiện chung",
  spatial_temporal_candidate: "Ứng viên không gian-thời gian",
  unknown: "Chưa rõ loại hình",
};

export function formatVnDateTime(isoString?: string | null): string {
  if (!isoString) return "Chưa rõ";
  try {
    const dt = new Date(isoString);
    return new Intl.DateTimeFormat("vi-VN", {
      timeZone: "Asia/Ho_Chi_Minh",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    }).format(dt);
  } catch {
    return isoString;
  }
}

export function formatVnDate(isoString?: string | null): string {
  if (!isoString) return "Chưa rõ";
  try {
    const dt = new Date(isoString);
    return new Intl.DateTimeFormat("vi-VN", {
      timeZone: "Asia/Ho_Chi_Minh",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).format(dt);
  } catch {
    return isoString;
  }
}
