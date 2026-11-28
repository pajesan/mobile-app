import '../services/api.dart';

class ServiceRequest {
  const ServiceRequest(this.data);
  final Json data;
  int get id => data['id'] as int;
  String get number => data['number'] as String;
  String get status => data['status'] as String;
  String get description => data['description'] as String;
  String get location => "${data['building_name']} · ${data['room_number']}";
  bool get archived => status == 'completed' || status == 'closed';
}
