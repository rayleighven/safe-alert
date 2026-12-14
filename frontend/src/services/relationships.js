// Relationships offered when recording a household member. The relationship is
// always "to the head of family", so the head itself is chosen separately on
// the household form and is not part of this list.
export const RELATIONSHIP_OPTIONS = [
  'Spouse',
  'Husband',
  'Wife',
  'Son',
  'Daughter',
  'Child',
  'Mother',
  'Father',
  'Brother',
  'Sister',
  'Grandchild',
  'Grandparent',
  'Cousin',
  'Nephew',
  'Niece',
  'Relative',
  'Household helper',
]

// Matches backend households.views.HEAD_RELATIONSHIPS — a member carrying one
// of these labels is the household head (and its number becomes the contact).
const HEAD_RELATIONSHIPS = new Set(['head', 'head of family', 'household head', 'head of household'])

export function isHeadRelationship(relationship) {
  return HEAD_RELATIONSHIPS.has((relationship || '').trim().toLowerCase())
}
