# Special Categories JSON Fix

## Problem
When viewing referral details, fields stored as JSON arrays were displaying raw JSON like:
```
Special Categories: []
Urgent Case: ["Critically Ill"]
Level of Consciousness: ["Conscious", "Other"]
Physician Recommendations: []
Setup Required: ["ICU"]
```

Instead of readable text like:
```
Special Categories: None
Urgent Case: Critically Ill
Level of Consciousness: Conscious, Other custom value
Physician Recommendations: None
Setup Required: ICU
```

## Root Cause
These fields are stored in the database as JSON arrays (serialized with `json.dumps()` during form submission), but the frontend was displaying the raw JSON string instead of parsing and formatting it.

## Solution
Added JSON parsing and display logic for all affected fields:

### Fields Fixed:
1. **Special Categories** - Parses JSON array and displays as comma-separated list
2. **Urgent Case** - Parses JSON array, handles "Other" custom values
3. **Level of Consciousness (LOC)** - Parses JSON array, handles "Other" custom values
4. **Physician Recommendations** - Parses JSON array, handles "Other" custom values
5. **Setup Required** - Parses JSON array, handles "Other" custom values

### How It Works:
Each field now:
1. Checks if the value exists and is not empty
2. Attempts to parse as JSON array
3. If successful, joins array elements with ", " separator
4. If field contains "Other", appends the custom value from the *-other field
5. Falls back to displaying the raw value if parsing fails
6. Shows "None" or appropriate default if no data exists

## Example Code Pattern:
```javascript
// Parse and display Special Categories (JSON array)
var specialCategoriesDisplay = 'None';
if (specialCategories && specialCategories.trim() && specialCategories !== '[]') {
  try {
    var categories = JSON.parse(specialCategories);
    if (Array.isArray(categories) && categories.length > 0) {
      specialCategoriesDisplay = categories.join(', ');
    }
  } catch(e) {
    specialCategoriesDisplay = specialCategories;
  }
}
document.getElementById('viewSpecialCategories').textContent = specialCategoriesDisplay;
```

## Testing
1. Submit a referral with:
   - Multiple special categories (PWD, OSCA, Indigent, Solo Parent)
   - Urgent case with "Other" selected
   - LOC with "Other" selected
   - Multiple recommendations
   - Multiple setup requirements

2. View the referral in My Referrals

3. Verify all JSON fields now display as readable comma-separated lists

## Files Modified
- `templates/rhu_my_referrals.html` (lines 1691-1846)
