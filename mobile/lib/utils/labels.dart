String displayLabel(Object? value) {
  final words = (value ?? '').toString().split('_');
  return words
      .map(
        (word) =>
            word.isEmpty ? '' : '${word[0].toUpperCase()}${word.substring(1)}',
      )
      .join(' ');
}

String localTime(Object? value) {
  final parsed = DateTime.tryParse(value?.toString() ?? '');
  return parsed == null ? '' : parsed.toLocal().toString().substring(0, 16);
}
