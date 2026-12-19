import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ImagePlus, Pencil, Star, Trash2, Upload } from "lucide-react";
import {
  apiFetch,
  uploadCategoryImage,
  uploadGalleryImage,
  type PaginatedResponse,
  type Service,
  type ServiceCategoryImageRecord,
  type ServiceCategoryRecord,
} from "../lib/api";
import {
  DataTable,
  EmptyState,
  LoadingSkeleton,
  Modal,
  PageHeader,
  PrimaryButton,
  SecondaryButton,
  type DataTableColumn,
} from "../components/ui";
import { fetchAllPages } from "../lib/pagination";
import { ServiceMasterEditor } from "../components/ServiceMasterEditor";
import { StatusBadge } from "../components/StatusBadge";

export function ServicesPage() {
  const queryClient = useQueryClient();
  const [error, setError] = useState("");
  const [uploadingId, setUploadingId] = useState<number | null>(null);
  const [editingCat, setEditingCat] = useState<ServiceCategoryRecord | null>(null);

  // Gallery upload modal state (with preview before saving)
  const [showUploadModal, setShowUploadModal] = useState(false);
  const [pendingFile, setPendingFile] = useState<File | null>(null);
  const [pendingPreviewUrl, setPendingPreviewUrl] = useState<string | null>(null);
  const [pendingCategoryId, setPendingCategoryId] = useState<string>("");
  const [pendingAltText, setPendingAltText] = useState("");
  const [pendingPrimary, setPendingPrimary] = useState(false);
  const [uploadingGallery, setUploadingGallery] = useState(false);

  useEffect(() => {
    return () => {
      if (pendingPreviewUrl) URL.revokeObjectURL(pendingPreviewUrl);
    };
  }, [pendingPreviewUrl]);

  const { data: categories, isLoading: catLoading } = useQuery({
    queryKey: ["service-categories-admin"],
    queryFn: () => apiFetch<PaginatedResponse<ServiceCategoryRecord>>("/service-categories/"),
  });

  const { data: galleryData } = useQuery({
    queryKey: ["service-category-images"],
    queryFn: () =>
      apiFetch<PaginatedResponse<ServiceCategoryImageRecord>>("/service-category-images/"),
  });

  const { data, isLoading, isError, error: svcError } = useQuery({
    queryKey: ["services"],
    queryFn: () => fetchAllPages<Service>("/services/"),
  });
  const [svcSearch, setSvcSearch] = useState("");
  const [svcCatFilter, setSvcCatFilter] = useState("");
  const filteredServices = (data || []).filter((s) => {
    const matchCat = !svcCatFilter || String(s.category) === svcCatFilter;
    const q = svcSearch.trim().toLowerCase();
    const matchQ = !q || s.code.toLowerCase().includes(q) || s.name.toLowerCase().includes(q) || (s.sac_code || "").toLowerCase().includes(q);
    return matchCat && matchQ;
  });

  const invalidateCatalog = () => {
    queryClient.invalidateQueries({ queryKey: ["service-categories-admin"] });
    queryClient.invalidateQueries({ queryKey: ["service-category-images"] });
    queryClient.invalidateQueries({ queryKey: ["gst-categories-billing"] });
  };

  const handleImageUpload = async (catId: number, file: File | undefined) => {
    if (!file) return;
    setError("");
    setUploadingId(catId);
    try {
      await uploadCategoryImage(catId, file);
      invalidateCatalog();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setUploadingId(null);
    }
  };

  const handleRemoveImage = async (catId: number) => {
    setError("");
    try {
      await apiFetch(`/service-categories/${catId}/image/`, { method: "DELETE" });
      invalidateCatalog();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleToggleServiceActive = async (service: Service) => {
    setError("");
    try {
      await apiFetch(`/services/${service.id}/`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !service.is_active }),
      });
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["services"] }),
        queryClient.invalidateQueries({ queryKey: ["services-list"] }),
        queryClient.invalidateQueries({ queryKey: ["services-billing"] }),
        queryClient.invalidateQueries({ queryKey: ["quick-bill-services"] }),
      ]);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleToggleActive = async (cat: ServiceCategoryRecord) => {
    setError("");
    try {
      await apiFetch(`/service-categories/${cat.id}/`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !cat.is_active }),
      });
      invalidateCatalog();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleSaveCategoryEdit = async () => {
    if (!editingCat) return;
    setError("");
    try {
      await apiFetch(`/service-categories/${editingCat.id}/`, {
        method: "PATCH",
        body: JSON.stringify({
          name: editingCat.name,
          description: editingCat.description,
          sort_order: Number(editingCat.sort_order),
          starting_price: editingCat.starting_price || null,
          image_alt_text: editingCat.image_alt_text,
        }),
      });
      setEditingCat(null);
      invalidateCatalog();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleReassignPhoto = async (photoId: number, categoryVal: string) => {
    setError("");
    try {
      await apiFetch(`/service-category-images/${photoId}/`, {
        method: "PATCH",
        body: JSON.stringify({ category: categoryVal ? Number(categoryVal) : null }),
      });
      invalidateCatalog();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleSetMainPhoto = async (photoId: number) => {
    setError("");
    try {
      await apiFetch(`/service-category-images/${photoId}/set-primary/`, {
        method: "POST",
      });
      invalidateCatalog();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleDeleteGalleryPhoto = async (photoId: number) => {
    setError("");
    try {
      await apiFetch(`/service-category-images/${photoId}/`, { method: "DELETE" });
      invalidateCatalog();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleSelectPendingFile = (file: File | undefined) => {
    if (!file) return;
    if (pendingPreviewUrl) URL.revokeObjectURL(pendingPreviewUrl);
    setPendingFile(file);
    setPendingPreviewUrl(URL.createObjectURL(file));
  };

  const handleSaveGalleryUpload = async () => {
    if (!pendingFile) return;
    setUploadingGallery(true);
    setError("");
    try {
      await uploadGalleryImage(
        pendingFile,
        pendingCategoryId ? Number(pendingCategoryId) : null,
        pendingAltText,
        pendingPrimary
      );
      setShowUploadModal(false);
      setPendingFile(null);
      if (pendingPreviewUrl) URL.revokeObjectURL(pendingPreviewUrl);
      setPendingPreviewUrl(null);
      setPendingCategoryId("");
      setPendingAltText("");
      setPendingPrimary(false);
      invalidateCatalog();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setUploadingGallery(false);
    }
  };

  const galleryPhotos = galleryData?.results || [];
  const unassignedPhotos = galleryPhotos.filter((p) => p.category === null);
  const assignedPhotos = galleryPhotos.filter((p) => p.category !== null);

  const serviceColumns: DataTableColumn<Service>[] = [
    {
      key: "code",
      header: "Code",
      render: (s) => (
        <span className="font-mono text-xs text-[var(--text-secondary)]">{s.code}</span>
      ),
    },
    {
      key: "name",
      header: "Service",
      render: (s) => (
        <span className="font-semibold text-[var(--text-primary)]">{s.name}</span>
      ),
    },
    {
      key: "category",
      header: "Category",
      render: (s) => (
        <span className="text-[var(--text-secondary)]">{s.category_name}</span>
      ),
    },
    {
      key: "unit",
      header: "Unit",
      render: (s) => (
        <span className="text-xs text-[var(--text-secondary)]">{s.unit}</span>
      ),
    },
    {
      key: "rate",
      header: "Price (GST Incl. ₹)",
      align: "right",
      render: (s) => (
        <span className="font-semibold text-[var(--text-primary)]">₹{s.base_price}</span>
      ),
    },
    {
      key: "gst",
      header: "GST / Split",
      align: "right",
      render: (s) =>
        s.gst_summary ? (
          <div className="text-xs">
            <span className="font-semibold text-[var(--accent-primary)]">{s.gst_summary.gst_rate}%</span>
            <span className="block text-[10px] text-[var(--text-secondary)]">
              C {s.gst_summary.cgst_rate}% / S {s.gst_summary.sgst_rate}%
            </span>
          </div>
        ) : (
          <span className="text-xs text-amber-700">Pending</span>
        ),
    },
    {
      key: "sac",
      header: "SAC",
      render: (s) => (
        <span className="font-mono text-xs text-[var(--text-secondary)]">
          {s.gst_summary?.sac_code || s.sac_code || "—"}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      align: "right",
      render: (s) => <StatusBadge status={s.is_active ? "ACTIVE" : "INACTIVE"} />,
    },
  ];

  return (
    <div className="space-y-8">
      <PageHeader
        title="Service Categories & Photos"
        subtitle="Upload and manage service category photographs, gallery assignments, starting prices, and base rates."
        actions={
          <PrimaryButton onClick={() => setShowUploadModal(true)}>
            <Upload className="h-4 w-4" /> Upload Gallery Photo
          </PrimaryButton>
        }
      />

      {error && (
        <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Upload Gallery Photo Modal with Preview */}
      <Modal
        open={showUploadModal}
        onClose={() => setShowUploadModal(false)}
        title="Upload Service Photo"
        subtitle="Preview your photo, assign a category, or leave unassigned."
        maxWidth="md"
        footer={
          <>
            <SecondaryButton onClick={() => setShowUploadModal(false)}>Cancel</SecondaryButton>
            <PrimaryButton
              onClick={handleSaveGalleryUpload}
              disabled={!pendingFile || uploadingGallery}
            >
              {uploadingGallery ? "Uploading..." : "Save Photo"}
            </PrimaryButton>
          </>
        }
      >
        <div className="space-y-4">
          {pendingPreviewUrl ? (
            <div className="aspect-[16/10] w-full rounded-2xl overflow-hidden border border-[var(--border-subtle)] bg-[var(--bg-canvas)]">
              <img
                src={pendingPreviewUrl}
                alt="Upload Preview"
                className="w-full h-full object-cover"
              />
            </div>
          ) : (
            <label className="aspect-[16/10] w-full rounded-2xl border-2 border-dashed border-[var(--border-subtle)] bg-[var(--bg-canvas)]/50 flex flex-col items-center justify-center cursor-pointer hover:border-[var(--accent-primary)] transition">
              <ImagePlus className="h-8 w-8 text-[var(--accent-primary)] mb-2" />
              <span className="text-xs font-semibold text-[var(--text-primary)]">
                Choose JPG, PNG, or WEBP image
              </span>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="hidden"
                onChange={(e) => handleSelectPendingFile(e.target.files?.[0])}
              />
            </label>
          )}

          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
              Assign to Category
            </label>
            <select
              value={pendingCategoryId}
              onChange={(e) => setPendingCategoryId(e.target.value)}
              className="ds-input"
            >
              <option value="">-- Unassigned (Assign later) --</option>
              {categories?.results.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
              Photo Description / Alt Text
            </label>
            <input
              value={pendingAltText}
              onChange={(e) => setPendingAltText(e.target.value)}
              placeholder="e.g., Luxury cottage exterior"
              className="ds-input"
            />
          </div>

          {pendingCategoryId && (
            <label className="inline-flex items-center gap-2 text-xs text-[var(--text-primary)] cursor-pointer">
              <input
                type="checkbox"
                checked={pendingPrimary}
                onChange={(e) => setPendingPrimary(e.target.checked)}
                className="accent-[var(--accent-primary)]"
              />
              Set as main category photo
            </label>
          )}
        </div>
      </Modal>

      {/* Category Edit Modal */}
      <Modal
        open={Boolean(editingCat)}
        onClose={() => setEditingCat(null)}
        title={editingCat ? `Edit Category: ${editingCat.code}` : "Edit Category"}
        subtitle="Update display name, starting price, order, and description."
        maxWidth="lg"
        footer={
          <>
            <SecondaryButton onClick={() => setEditingCat(null)}>Cancel</SecondaryButton>
            <PrimaryButton onClick={handleSaveCategoryEdit}>Save Category</PrimaryButton>
          </>
        }
      >
        {editingCat && (
          <div className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                  Display Name
                </label>
                <input
                  value={editingCat.name}
                  onChange={(e) => setEditingCat({ ...editingCat, name: e.target.value })}
                  placeholder="Display Name"
                  className="ds-input"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                  Starting Price (₹)
                </label>
                <input
                  type="number"
                  step="0.01"
                  value={editingCat.starting_price || ""}
                  onChange={(e) =>
                    setEditingCat({ ...editingCat, starting_price: e.target.value })
                  }
                  placeholder="Optional"
                  className="ds-input"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                  Display Order
                </label>
                <input
                  type="number"
                  value={editingCat.sort_order}
                  onChange={(e) =>
                    setEditingCat({ ...editingCat, sort_order: Number(e.target.value) })
                  }
                  className="ds-input"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                  Image Alt Text
                </label>
                <input
                  value={editingCat.image_alt_text}
                  onChange={(e) =>
                    setEditingCat({ ...editingCat, image_alt_text: e.target.value })
                  }
                  placeholder="Accessible photo description"
                  className="ds-input"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1">
                Description
              </label>
              <textarea
                rows={3}
                value={editingCat.description}
                onChange={(e) =>
                  setEditingCat({ ...editingCat, description: e.target.value })
                }
                placeholder="Short description..."
                className="ds-input"
              />
            </div>
          </div>
        )}
      </Modal>

      {/* Visual Service Categories */}
      <section className="space-y-4">
        <h2 className="text-base font-semibold text-[var(--text-primary)]">
          Visual Service Categories
        </h2>
        {catLoading && <LoadingSkeleton cards={4} rows={0} />}
        {categories && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
            {categories.results.map((cat) => (
              <div
                key={cat.id}
                className={`ds-card overflow-hidden flex flex-col transition-opacity ${
                  cat.is_active ? "" : "opacity-60"
                }`}
              >
                <div className="aspect-[16/10] bg-[var(--bg-canvas)] relative flex items-center justify-center overflow-hidden">
                  {cat.image_url ? (
                    <img
                      src={cat.image_url}
                      alt={cat.image_alt_text || cat.name}
                      loading="lazy"
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <div className="text-center text-[var(--text-secondary)]">
                      <ImagePlus className="h-8 w-8 mx-auto mb-1 opacity-60" />
                      <span className="text-xs">No photo uploaded</span>
                    </div>
                  )}
                  <span className="absolute top-3 right-3 rounded-[var(--radius-pill)] bg-[var(--bg-surface)]/95 border border-[var(--border-subtle)] px-2.5 py-0.5 text-[11px] font-semibold text-[var(--text-primary)]">
                    #{cat.sort_order}
                  </span>
                  {cat.gallery_images && cat.gallery_images.length > 1 && (
                    <span className="absolute bottom-3 left-3 rounded-[var(--radius-pill)] bg-black/70 text-white px-2.5 py-0.5 text-[10px] font-semibold">
                      +{cat.gallery_images.length - 1} gallery
                    </span>
                  )}
                </div>

                <div className="p-4 flex-1 flex flex-col justify-between space-y-3">
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="font-semibold text-sm text-[var(--text-primary)]">
                        {cat.name}
                      </h3>
                      <StatusBadge status={cat.is_active ? "ACTIVE" : "INACTIVE"} />
                    </div>
                    <p className="text-xs text-[var(--text-secondary)] line-clamp-2 mt-1">
                      {cat.description || "No description"}
                    </p>
                    {cat.starting_price && (
                      <p className="text-xs font-semibold text-[var(--accent-primary)] mt-1.5">
                        Starts at ₹{cat.starting_price}
                      </p>
                    )}
                  </div>

                  <div className="pt-3 border-t border-[var(--border-subtle)] flex flex-wrap items-center justify-between gap-2 text-xs">
                    <label className="inline-flex items-center gap-1.5 cursor-pointer text-[var(--accent-primary)] font-semibold hover:underline">
                      <Upload className="h-3.5 w-3.5" />
                      {uploadingId === cat.id
                        ? "Uploading..."
                        : cat.image_url
                        ? "Replace"
                        : "Upload Photo"}
                      <input
                        type="file"
                        accept="image/jpeg,image/png,image/webp"
                        className="hidden"
                        onChange={(e) => handleImageUpload(cat.id, e.target.files?.[0])}
                      />
                    </label>

                    <div className="flex items-center gap-2.5">
                      {cat.image_url && (
                        <button
                          type="button"
                          onClick={() => handleRemoveImage(cat.id)}
                          title="Remove Photo"
                          className="text-red-600 hover:text-red-700"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => setEditingCat(cat)}
                        className="inline-flex items-center gap-1 text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                      >
                        <Pencil className="h-3 w-3" /> Edit
                      </button>
                      <button
                        type="button"
                        onClick={() => handleToggleActive(cat)}
                        className={`font-medium ${
                          cat.is_active
                            ? "text-[var(--accent-primary)]"
                            : "text-[var(--accent-success)]"
                        }`}
                      >
                        {cat.is_active ? "Disable" : "Enable"}
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Unassigned Images Section */}
      {unassignedPhotos.length > 0 && (
        <section className="ds-card p-6 space-y-4 border-[var(--accent-primary)]/30">
          <div>
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Unassigned Images ({unassignedPhotos.length})
            </h2>
            <p className="text-xs text-[var(--text-secondary)]">
              Photos that could not be confidently matched to a single service category. Assign them manually below.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {unassignedPhotos.map((photo) => (
              <div
                key={photo.id}
                className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/40 overflow-hidden flex flex-col"
              >
                <div className="aspect-[16/10] bg-[var(--bg-canvas)]">
                  {photo.image_url && (
                    <img
                      src={photo.image_url}
                      alt={photo.alt_text}
                      className="w-full h-full object-cover"
                    />
                  )}
                </div>
                <div className="p-3 space-y-2">
                  <p className="text-xs font-medium text-[var(--text-primary)] line-clamp-1">
                    {photo.detected_subject || photo.source_filename}
                  </p>
                  <select
                    value=""
                    onChange={(e) => handleReassignPhoto(photo.id, e.target.value)}
                    className="ds-input py-1.5 text-xs"
                  >
                    <option value="">-- Assign Category --</option>
                    {categories?.results.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    onClick={() => handleDeleteGalleryPhoto(photo.id)}
                    className="text-xs text-red-600 hover:underline inline-flex items-center gap-1"
                  >
                    <Trash2 className="h-3 w-3" /> Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* All Uploaded Gallery Photos */}
      {assignedPhotos.length > 0 && (
        <section className="ds-card p-6 space-y-4">
          <div>
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Uploaded Photo Gallery &amp; Assignments ({assignedPhotos.length})
            </h2>
            <p className="text-xs text-[var(--text-secondary)]">
              Reassign photos between categories or promote any photo as the main category card image.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {assignedPhotos.map((photo) => (
              <div
                key={photo.id}
                className="rounded-2xl border border-[var(--border-subtle)] bg-white overflow-hidden flex flex-col"
              >
                <div className="aspect-[16/10] bg-[var(--bg-canvas)] relative">
                  {photo.image_url && (
                    <img
                      src={photo.image_url}
                      alt={photo.alt_text}
                      className="w-full h-full object-cover"
                    />
                  )}
                  {photo.is_primary && (
                    <span className="absolute top-2.5 right-2.5 inline-flex items-center gap-1 rounded-[var(--radius-pill)] bg-[var(--accent-success)] text-white px-2.5 py-0.5 text-[10px] font-semibold">
                      <CheckCircle2 className="h-3 w-3" /> Main
                    </span>
                  )}
                </div>
                <div className="p-3 space-y-2 flex-1 flex flex-col justify-between">
                  <p className="text-xs font-medium text-[var(--text-primary)] line-clamp-2">
                    {photo.detected_subject || photo.source_filename}
                  </p>
                  <div className="space-y-2">
                    <select
                      value={photo.category ?? ""}
                      onChange={(e) => handleReassignPhoto(photo.id, e.target.value)}
                      className="ds-input py-1.5 text-xs"
                    >
                      <option value="">Unassigned</option>
                      {categories?.results.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.name}
                        </option>
                      ))}
                    </select>
                    <div className="flex items-center justify-between text-xs">
                      {!photo.is_primary ? (
                        <button
                          type="button"
                          onClick={() => handleSetMainPhoto(photo.id)}
                          className="inline-flex items-center gap-1 font-semibold text-[var(--accent-primary)] hover:underline"
                        >
                          <Star className="h-3 w-3" /> Set as Main
                        </button>
                      ) : (
                        <span className="text-[11px] text-[var(--accent-success)] font-medium">
                          Active Main Image
                        </span>
                      )}
                      <button
                        type="button"
                        onClick={() => handleDeleteGalleryPhoto(photo.id)}
                        className="text-red-600 hover:text-red-700"
                        title="Delete photo"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      <ServiceMasterEditor categories={categories?.results || []}>{edit => (
      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div><h2 className="text-lg font-semibold">Service master</h2><p className="text-sm text-[var(--text-secondary)]">Manage item codes, prices and GST category links.</p></div>
          <PrimaryButton onClick={() => edit()}>Add service</PrimaryButton>
        </div>
      {/* Configured Services Table */}
      <section className="space-y-3">
        <h2 className="text-base font-semibold text-[var(--text-primary)]">
          Configured Services &amp; Base Rates
        </h2>
        {isLoading && <LoadingSkeleton rows={5} />}
        {isError && (
          <div className="ds-card border-red-200 bg-red-50/70 p-4 text-sm text-red-700">
            {(svcError as Error).message}
          </div>
        )}
        {data && (
          <DataTable
            columns={[
              ...serviceColumns,
              {
                key: "edit",
                header: "Actions",
                align: "right",
                render: (service: Service) => (
                  <div className="inline-flex items-center gap-2">
                    <SecondaryButton size="sm" onClick={() => edit(service)}>
                      <Pencil size={14} /> Edit
                    </SecondaryButton>
                    <button
                      type="button"
                      onClick={() => void handleToggleServiceActive(service)}
                      className={`text-xs font-semibold hover:underline ${
                        service.is_active ? "text-red-600" : "text-[var(--accent-success)]"
                      }`}
                    >
                      {service.is_active ? "Deactivate" : "Activate"}
                    </button>
                  </div>
                ),
              },
            ]}
            data={filteredServices}
            toolbar={
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <input
                  type="text"
                  value={svcSearch}
                  onChange={(e) => setSvcSearch(e.target.value)}
                  placeholder="Search by item code, service name, or SAC..."
                  className="ds-input"
                />
                <select
                  value={svcCatFilter}
                  onChange={(e) => setSvcCatFilter(e.target.value)}
                  className="ds-input"
                >
                  <option value="">All GST Categories</option>
                  {(categories?.results || []).map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>
            }
            rowKey={(s) => s.id}
            emptyState={
              <EmptyState
                title="No services configured yet"
                description="Configured catalog services and base rates will appear here."
              />
            }
          />
        )}
      </section>
      </section>
      )}</ServiceMasterEditor>
    </div>
  );
}
