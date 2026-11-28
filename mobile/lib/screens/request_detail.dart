import 'dart:io';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import '../models/service_request.dart';
import '../services/api.dart';
import '../utils/labels.dart';
import '../widgets/async_panel.dart';
import 'request_form.dart';

class RequestDetail extends StatefulWidget {
  const RequestDetail(this.api, this.id, {super.key});
  final Api api;
  final int id;
  @override
  State<RequestDetail> createState() => _RequestDetailState();
}

class _RequestDetailState extends State<RequestDetail> {
  late Future<Json> data = load();
  bool busy = false;
  String get path => 'requests/${widget.id}/';

  Future<Json> load() async => await widget.api.send('GET', path) as Json;
  void refresh() => setState(() {
    data = load();
  });

  Future<void> action(
    String action, {
    required String title,
    bool notes = false,
    bool photo = false,
  }) async {
    final result = await showDialog<({String notes, XFile? photo})>(
      context: context,
      builder: (_) => WorkDialog(title: title, notes: notes, photo: photo),
    );
    if (result == null || !mounted) return;
    setState(() => busy = true);
    try {
      await widget.api.send(
        'POST',
        '${path}actions/',
        data: {'action': action, 'remarks': result.notes},
        photo: result.photo,
      );
      if (mounted) refresh();
    } catch (failure) {
      if (mounted)
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text(failure.toString())));
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> attach() async {
    setState(() => busy = true);
    try {
      final photo = await ImagePicker().pickImage(
        source: ImageSource.gallery,
        maxWidth: 1800,
        imageQuality: 85,
      );
      if (photo == null) return;
      await widget.api.send('POST', '${path}attachments/', photo: photo);
      if (mounted) refresh();
    } catch (failure) {
      if (mounted)
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text(failure.toString())));
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: const Text('Request details'),
      actions: [
        IconButton(
          onPressed: busy ? null : refresh,
          tooltip: 'Refresh',
          icon: const Icon(Icons.refresh),
        ),
      ],
    ),
    body: AsyncPanel(
      future: data,
      onRetry: refresh,
      builder: (record) {
        final item = ServiceRequest(record);
        final technician = widget.api.technician;
        final editable = !technician && item.status == 'submitted';
        return ListView(
          padding: const EdgeInsets.all(18),
          children: [
            Text(
              record['category_name'] as String,
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            SelectableText(item.number),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              children: [
                Chip(label: Text(displayLabel(item.status))),
                Chip(
                  label: Text('${displayLabel(record['priority'])} priority'),
                ),
              ],
            ),
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: const Icon(Icons.place_outlined),
              title: Text(item.location),
              subtitle: Text('Submitted ${localTime(record['submitted_at'])}'),
            ),
            Text(item.description),
            if (record['technician_name'] != null)
              Text('Technician: ${record['technician_name']}'),
            if ((record['completion_notes'] as String).isNotEmpty) ...[
              const SizedBox(height: 16),
              const Text(
                'Completion notes',
                style: TextStyle(fontWeight: FontWeight.bold),
              ),
              Text(record['completion_notes'] as String),
            ],
            if (busy) const LinearProgressIndicator(),
            if (editable) ...[
              OutlinedButton(
                onPressed: busy
                    ? null
                    : () async {
                        final saved = await Navigator.push<bool>(
                          context,
                          MaterialPageRoute(
                            builder: (_) =>
                                RequestForm(widget.api, existing: item),
                          ),
                        );
                        if (saved == true && mounted) refresh();
                      },
                child: const Text('Edit pending request'),
              ),
              OutlinedButton(
                onPressed: busy ? null : attach,
                child: const Text('Add supporting photo'),
              ),
            ],
            if (technician && item.status == 'assigned')
              FilledButton(
                onPressed: busy
                    ? null
                    : () => action('start', title: 'Start maintenance'),
                child: const Text('Start maintenance'),
              ),
            if (technician && item.status == 'in_progress') ...[
              OutlinedButton(
                onPressed: busy
                    ? null
                    : () => action(
                        'progress',
                        title: 'Record work update',
                        notes: true,
                      ),
                child: const Text('Record work update'),
              ),
              OutlinedButton(
                onPressed: busy ? null : attach,
                child: const Text('Upload completion photo'),
              ),
              FilledButton(
                onPressed: busy
                    ? null
                    : () => action(
                        'complete',
                        title: 'Complete maintenance',
                        notes: true,
                        photo: true,
                      ),
                child: const Text('Complete maintenance'),
              ),
            ],
            if (!technician && item.status == 'completed')
              FilledButton(
                onPressed: busy
                    ? null
                    : () => action('close', title: 'Acknowledge resolution'),
                child: const Text('Acknowledge resolution'),
              ),
            for (final photo
                in (record['attachments'] as List).cast<Json>()) ...[
              const SizedBox(height: 14),
              Text(
                photo['completion'] == true
                    ? 'Completion photo'
                    : 'Problem photo',
              ),
              Image.network(
                widget.api.uri(photo['url'] as String).toString(),
                headers: widget.api.headers,
                height: 210,
                fit: BoxFit.contain,
                errorBuilder: (_, _, _) => const Text('Photo unavailable.'),
              ),
            ],
            const SizedBox(height: 16),
            Text(
              'Status and activity',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            for (final entry
                in (record['history'] as List).cast<Json>().reversed)
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.history),
                title: Text(
                  '${displayLabel(entry['status'])} · ${displayLabel(entry['action'])}',
                ),
                subtitle: Text(
                  "${localTime(entry['created_at'])} · ${entry['actor__username']}\n${entry['remarks']}",
                ),
              ),
          ],
        );
      },
    ),
  );
}

class WorkDialog extends StatefulWidget {
  const WorkDialog({
    super.key,
    required this.title,
    required this.notes,
    required this.photo,
  });
  final String title;
  final bool notes, photo;

  @override
  State<WorkDialog> createState() => _WorkDialogState();
}

class _WorkDialogState extends State<WorkDialog> {
  final notes = TextEditingController();
  final form = GlobalKey<FormState>();
  XFile? photo;
  String? error;

  @override
  void dispose() {
    notes.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: Text(widget.title),
    content: Form(
      key: form,
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (widget.notes)
              TextFormField(
                controller: notes,
                maxLength: 4000,
                maxLines: 3,
                decoration: const InputDecoration(labelText: 'Work notes'),
                validator: (text) =>
                    text!.trim().isEmpty ? 'Enter work notes' : null,
              ),
            if (widget.photo)
              OutlinedButton(
                onPressed: () async {
                  try {
                    final picked = await ImagePicker().pickImage(
                      source: ImageSource.gallery,
                      maxWidth: 1800,
                      imageQuality: 85,
                    );
                    if (mounted && picked != null)
                      setState(() {
                        photo = picked;
                        error = null;
                      });
                  } catch (_) {
                    if (mounted)
                      setState(
                        () => error = 'Could not open the photo picker.',
                      );
                  }
                },
                child: Text(
                  photo == null ? 'Select completion photo' : 'Change photo',
                ),
              ),
            if (photo != null) Image.file(File(photo!.path), height: 100),
            if (error != null) Text(error!),
            if (!widget.notes) const Text('Confirm this status update.'),
          ],
        ),
      ),
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.pop(context),
        child: const Text('Cancel'),
      ),
      FilledButton(
        onPressed: () {
          if (form.currentState!.validate())
            Navigator.pop(context, (notes: notes.text.trim(), photo: photo));
        },
        child: const Text('Confirm'),
      ),
    ],
  );
}
