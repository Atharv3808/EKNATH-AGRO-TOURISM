import { Modal } from "./Modal";
import { PrimaryButton, SecondaryButton } from "./Buttons";

interface ConfirmDialogProps {
  open: boolean;
  onClose: () => void;
  onConfirm: () => void;
  title: string;
  description: string;
  confirmLabel?: string;
  loading?: boolean;
}

export function ConfirmDialog({
  open,
  onClose,
  onConfirm,
  title,
  description,
  confirmLabel = "Confirm",
  loading = false,
}: ConfirmDialogProps) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={title}
      maxWidth="sm"
      footer={
        <>
          <SecondaryButton onClick={onClose} disabled={loading}>
            Cancel
          </SecondaryButton>
          <PrimaryButton onClick={onConfirm} disabled={loading}>
            {loading ? "Processing..." : confirmLabel}
          </PrimaryButton>
        </>
      }
    >
      <p className="text-sm text-[var(--text-secondary)] leading-relaxed">{description}</p>
    </Modal>
  );
}
