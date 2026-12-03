const LOOKS: [RegExp, string, string][] = [
  [/pizz|margarita|pepperoni/i, '🍕', 'from-orange-200 to-rose-300'],
  [/burger|hamburg|clásica|doble/i, '🍔', 'from-amber-200 to-orange-300'],
  [/papa|acompañ|frita/i, '🍟', 'from-yellow-100 to-amber-300'],
  [/bebida|refresco|jugo|soda/i, '🥤', 'from-sky-100 to-cyan-300'],
  [/sushi|roll|sashimi/i, '🍣', 'from-emerald-100 to-teal-300'],
  [/postre|helado|dulce/i, '🍰', 'from-pink-100 to-fuchsia-300'],
  [/café|desayuno/i, '☕', 'from-stone-200 to-amber-300'],
]

/** Ilustración para lo que aún no tiene foto, elegida por las palabras del nombre. */
export function foodLook(text: string): { emoji: string; gradient: string } {
  const [, emoji, gradient] = LOOKS.find(([pattern]) => pattern.test(text)) ?? [
    null,
    '🍽️',
    'from-orange-100 to-amber-200',
  ]
  return { emoji, gradient }
}
