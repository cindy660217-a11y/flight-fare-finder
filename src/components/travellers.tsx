import coat from "@/assets/travellers/coat.webp";
import coatSoft from "@/assets/travellers/coat-soft.webp";
import lookup from "@/assets/travellers/lookup.webp";
import lookupSoft from "@/assets/travellers/lookup-soft.webp";
import parent from "@/assets/travellers/parent.webp";
import parentSoft from "@/assets/travellers/parent-soft.webp";
import phone from "@/assets/travellers/phone.webp";
import phoneSoft from "@/assets/travellers/phone-soft.webp";
import raincoat from "@/assets/travellers/raincoat.webp";
import raincoatSoft from "@/assets/travellers/raincoat-soft.webp";
import skirt from "@/assets/travellers/skirt.webp";
import skirtSoft from "@/assets/travellers/skirt-soft.webp";
import suit from "@/assets/travellers/suit.webp";
import suitSoft from "@/assets/travellers/suit-soft.webp";
import { cn } from "@/lib/utils";

const travellers = {
  coat: { sharp: coat, soft: coatSoft },
  lookup: { sharp: lookup, soft: lookupSoft },
  parent: { sharp: parent, soft: parentSoft },
  phone: { sharp: phone, soft: phoneSoft },
  raincoat: { sharp: raincoat, soft: raincoatSoft },
  skirt: { sharp: skirt, soft: skirtSoft },
  suit: { sharp: suit, soft: suitSoft },
};
export type TravellerName = keyof typeof travellers;

/** Decorative figure. `soft` draws it out of focus, like the edges of the crowd. */
export function Traveller({
  name,
  soft = false,
  className,
}: {
  name: TravellerName;
  soft?: boolean;
  className?: string;
}) {
  return (
    <img
      src={travellers[name][soft ? "soft" : "sharp"]}
      alt=""
      width={240}
      height={340}
      className={cn("traveller", className)}
    />
  );
}

/** Decorative figure that slips out of focus while a neighbouring card is hovered. */
export function FocusTraveller({ name }: { name: TravellerName }) {
  return (
    <span className="focus-traveller" aria-hidden="true">
      <Traveller name={name} />
      <Traveller name={name} soft />
    </span>
  );
}
