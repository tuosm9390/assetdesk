import { Printer, X } from 'lucide-react';
import { QRCodeSVG } from 'qrcode.react';
import { ASSET_CATEGORY_LABELS, type HardwareAsset } from '@/features/assets/types';

export function QrLabelModal({
  asset,
  onClose,
}: {
  asset: HardwareAsset;
  onClose: () => void;
}) {
  const assetUrl = `${window.location.origin}/assets/${asset.id}`;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 print:bg-white print:p-0">
      <div className="w-full max-w-md rounded-2xl bg-white shadow-xl border border-slate-200 overflow-hidden print:shadow-none print:border-0">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 print:hidden">
          <div>
            <h3 className="text-base font-bold text-slate-900">QR 자산 스티커 라벨</h3>
            <p className="text-xs text-slate-500">장비 뒷면에 부착해 스캔 즉시 이력을 조회할 수 있습니다.</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-6">
          <div className="rounded-xl border-2 border-dashed border-slate-300 bg-white p-5 flex items-center gap-5 print:border-solid print:border-slate-900">
            <div className="shrink-0 rounded-lg border border-slate-200 p-2 bg-white">
              <QRCodeSVG value={assetUrl} size={112} level="M" />
            </div>
            <div className="min-w-0 flex-1 space-y-1">
              <p className="text-[11px] font-bold uppercase tracking-wider text-indigo-600">
                AssetDesk Property
              </p>
              <p className="text-lg font-extrabold tracking-tight text-slate-900 font-mono">
                {asset.asset_tag}
              </p>
              <p className="text-xs font-semibold text-slate-800 truncate">{asset.name}</p>
              <p className="text-[11px] text-slate-500">
                {ASSET_CATEGORY_LABELS[asset.category]} · {asset.manufacturer || '미상'}
              </p>
              <p className="text-[11px] font-mono text-slate-500 truncate">
                S/N: {asset.serial_number}
              </p>
            </div>
          </div>

          <p className="mt-3 text-[11px] text-slate-400 break-all print:hidden">
            링크: {assetUrl}
          </p>
        </div>

        <div className="flex justify-end gap-2 border-t border-slate-200 bg-slate-50 px-5 py-3.5 print:hidden">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
          >
            닫기
          </button>
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 cursor-pointer"
          >
            <Printer className="h-4 w-4" />
            라벨 인쇄
          </button>
        </div>
      </div>
    </div>
  );
}
