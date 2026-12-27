export function BrandMark({ size = 24 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      aria-hidden="true"
      style={{ flexShrink: 0 }}
    >
      <rect width="32" height="32" rx="9" fill="#2955ce" />
      <path d="M6 8H26L23 13H15L10 24H5L10 13H6Z" fill="white" />
      <path d="M19 15H24L20 24H15Z" fill="#bdceff" />
    </svg>
  );
}
