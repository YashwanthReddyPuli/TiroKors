import { useId, useRef, useState } from "react";
import { X } from "lucide-react";
import { joinCommaList, splitCommaList } from "../utils";

interface Props {
  label: string;
  value: string;
  placeholder: string;
  onChange: (value: string) => void;
}

// The parent always has the complete value, including the last unfinished tag.
// Switching tabs or saving without pressing Enter therefore preserves input.
export function PreferenceList({ label, value, placeholder, onChange }: Props) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [typing, setTyping] = useState(false);
  const boundary = typing ? value.lastIndexOf(",") + 1 : value.length;
  const items = splitCommaList(value.slice(0, boundary));
  const draft = value.slice(boundary).trimStart();
  return (
    <div className="field">
      <label className="field-label" htmlFor={id}>{label}</label>
      <div className="preference-list">
        {items.map((item, index) => (
          <button
            type="button"
            className="preference-tag"
            key={index}
            aria-label={`Remove ${item} from ${label}`}
            onClick={() => {
              const next = items.filter((_, i) => i !== index);
              onChange(joinCommaList([...next, draft].filter(Boolean)));
              input.current?.focus();
            }}
          >
            {item} <X size={13} />
          </button>
        ))}
        <input
          id={id}
          ref={input}
          value={draft}
          placeholder={items.length ? "Add…" : placeholder}
          onChange={(event) => {
            setTyping(true);
            onChange(joinCommaList([...items, event.target.value]));
          }}
          onBlur={() => setTyping(false)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.nativeEvent.isComposing) {
              event.preventDefault();
              setTyping(false);
            }
          }}
        />
      </div>
    </div>
  );
}
