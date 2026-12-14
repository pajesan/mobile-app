import 'dart:io';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import '../models/service_request.dart';
import '../services/api.dart';
import '../widgets/async_panel.dart';

class RequestForm extends StatefulWidget {
  const RequestForm(this.api, {super.key, this.existing});
  final Api api;
  final ServiceRequest? existing;
  @override
  State<RequestForm> createState() => _RequestFormState();
}

class _RequestFormState extends State<RequestForm> {
  final form = GlobalKey<FormState>();
  final description = TextEditingController();
  late Future<List<List<Json>>> choices;
  Future<List<Json>>? roomChoices;
  int? category, building, room;
  XFile? photo;
  bool busy = false;
  String? error;

  @override
  void initState() {
    super.initState();
    final item = widget.existing;
    if (item != null) {
      description.text = item.description;
      category = item.data['category'] as int;
      building = item.data['building'] as int;
      room = item.data['room'] as int;
      roomChoices = loadRooms();
    }
    choices = loadChoices();
  }

  Future<List<List<Json>>> loadChoices() => Future.wait([
    widget.api.pages('categories/'),
    widget.api.pages('buildings/'),
  ]);

  Future<List<Json>> loadRooms() =>
      widget.api.pages('rooms/?building=$building');

  Future<void> selectPhoto() async {
    try {
      final picked = await ImagePicker().pickImage(
        source: ImageSource.gallery,
        maxWidth: 1800,
        imageQuality: 85,
      );
      if (mounted && picked != null) setState(() => photo = picked);
    } catch (failure) {
      if (mounted) setState(() => error = 'Could not open the photo picker.');
    }
  }

  Future<void> save() async {
    if (!(form.currentState?.validate() ?? false)) return;
    if (room == null) {
      setState(() {
        error = building == null
            ? 'Select a building and room before submitting.'
            : 'Select a room before submitting.';
      });
      return;
    }
    setState(() {
      busy = true;
      error = null;
    });
    try {
      final item = widget.existing;
      await widget.api.send(
        item == null ? 'POST' : 'PATCH',
        item == null ? 'requests/' : 'requests/${item.id}/',
        data: {
          'category': category,
          'room': room,
          'description': description.text.trim(),
        },
        photo: item == null ? photo : null,
      );
      if (mounted) Navigator.pop(context, true);
    } catch (failure) {
      if (mounted) setState(() => error = failure.toString());
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  void dispose() {
    description.dispose();
    super.dispose();
  }

  Widget dropdown(
    String label,
    List<Json> entries,
    int? selected,
    String field,
    ValueChanged<int?> select,
  ) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 14),
      child: DropdownButtonFormField<int>(
        key: ValueKey('$label-$selected'),
        initialValue: entries.any((row) => row['id'] == selected)
            ? selected
            : null,
        isExpanded: true,
        decoration: InputDecoration(labelText: label),
        items: [
          for (final row in entries)
            DropdownMenuItem(
              value: row['id'] as int,
              child: Text(row[field] as String),
            ),
        ],
        onChanged: busy ? null : select,
        validator: (value) =>
            value == null ? 'Select a ${label.toLowerCase()}' : null,
      ),
    );
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: Text(
        widget.existing == null ? 'Report a problem' : 'Edit request',
      ),
    ),
    body: AsyncPanel(
      future: choices,
      onRetry: () => setState(() {
        choices = loadChoices();
      }),
      builder: (data) => Form(
        key: form,
        child: ListView(
          padding: const EdgeInsets.all(18),
          children: [
            dropdown(
              'Category',
              data[0],
              category,
              'name',
              (value) => setState(() => category = value),
            ),
            dropdown(
              'Building',
              data[1],
              building,
              'name',
              (value) => setState(() {
                building = value;
                room = null;
                roomChoices = value == null ? null : loadRooms();
              }),
            ),
            if (roomChoices != null)
              AsyncPanel(
                future: roomChoices!,
                onRetry: () => setState(() {
                  roomChoices = loadRooms();
                }),
                builder: (rooms) => rooms.isEmpty
                    ? const Text('This building has no available rooms.')
                    : dropdown(
                        'Room',
                        rooms,
                        room,
                        'number',
                        (value) => setState(() => room = value),
                      ),
              ),
            TextFormField(
              controller: description,
              maxLength: 4000,
              maxLines: 5,
              enabled: !busy,
              decoration: const InputDecoration(
                labelText: 'Problem description',
              ),
              validator: (value) =>
                  value!.trim().isEmpty ? 'Describe the problem' : null,
            ),
            if (widget.existing == null) ...[
              OutlinedButton.icon(
                onPressed: busy ? null : selectPhoto,
                icon: const Icon(Icons.add_a_photo_outlined),
                label: Text(
                  photo == null
                      ? 'Add supporting photo'
                      : 'Change supporting photo',
                ),
              ),
              if (photo != null)
                Image.file(File(photo!.path), height: 150, fit: BoxFit.contain),
            ],
            if (error != null)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 10),
                child: Text(error!),
              ),
            FilledButton(
              onPressed: busy ? null : save,
              child: Text(
                busy
                    ? 'Saving…'
                    : widget.existing == null
                    ? 'Submit request'
                    : 'Save changes',
              ),
            ),
          ],
        ),
      ),
    ),
  );
}
