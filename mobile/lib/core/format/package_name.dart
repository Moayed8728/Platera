/// False when the name already ends with the package size, like
/// `Broccoli · 250 g` or `Chicken breast, 1 kg`.
bool packageAddsToName(String name, String packageLabel) =>
    !name.toLowerCase().endsWith(' ${packageLabel.toLowerCase()}');
