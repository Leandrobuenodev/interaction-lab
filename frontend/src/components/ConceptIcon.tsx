const icons = [
  <path d="M4 5h16v11H9l-5 3zM8 9h8m-8 3h5" />,
  <path d="M4 5h7v5H4zm9 0h7v5h-7zM4 13h16v6H4z" />,
  <path d="m8 7-5 5 5 5m8-10 5 5-5 5m-2-12-4 14" />,
  <path d="M7 3h7l4 4v14H6V3zm6 0v5h5M9 12h6m-6 4h6" />,
  <path d="M12 3 5 6v5c0 5 3 8 7 10 4-2 7-5 7-10V6zM9 12l2 2 4-4" />,
  <path d="M4 12h4m8 0h4M12 4v4m0 8v4m-5-8 5-5 5 5-5 5z" />,
];

type ConceptIconProps = {
  index: number;
};

export function ConceptIcon({ index }: ConceptIconProps) {
  return (
    <svg
      width="25"
      height="25"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {icons[index]}
    </svg>
  );
}
