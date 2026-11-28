import 'package:flutter/material.dart';
import '../models/service_request.dart';
import '../services/api.dart';
import '../utils/labels.dart';
import '../widgets/async_panel.dart';
import 'request_detail.dart';
import 'request_form.dart';

class Home extends StatefulWidget {
  const Home(this.api, {super.key});
  final Api api;
  @override
  State<Home> createState() => _HomeState();
}

class _HomeState extends State<Home> {
  int tab = 0;
  late Future<List<Json>> records = load();
  bool signingOut = false;

  Future<List<Json>> load() =>
      widget.api.pages(tab == 2 ? 'notifications/' : 'requests/');
  void refresh() => setState(() {
    records = load();
  });

  Future<void> open(int id) async {
    await Navigator.push<void>(
      context,
      MaterialPageRoute(builder: (_) => RequestDetail(widget.api, id)),
    );
    if (mounted) refresh();
  }

  Future<void> openNotification(Json row) async {
    try {
      if (row['read'] != true) {
        await widget.api.send(
          'PATCH',
          "notifications/${row['id']}/",
          data: {'read': true},
        );
      }
      if (mounted) await open(row['service_request'] as int);
    } catch (failure) {
      if (mounted)
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text(failure.toString())));
    }
  }

  @override
  Widget build(BuildContext context) {
    final technician = widget.api.technician;
    final heading = [
      technician ? 'Assigned jobs' : 'My requests',
      'History',
      'Notifications',
      'Profile',
    ][tab];
    return Scaffold(
      appBar: AppBar(
        title: Text(heading),
        actions: [
          if (tab != 3)
            IconButton(
              onPressed: refresh,
              icon: const Icon(Icons.refresh),
              tooltip: 'Refresh',
            ),
        ],
      ),
      body: tab == 3
          ? Profile(widget.api)
          : AsyncPanel(
              future: records,
              onRetry: refresh,
              builder: (data) {
                if (tab == 2) {
                  if (data.isEmpty)
                    return const Center(child: Text('No notifications.'));
                  return ListView.builder(
                    itemCount: data.length,
                    itemBuilder: (context, index) {
                      final row = data[index];
                      return ListTile(
                        leading: Icon(
                          row['read'] == true
                              ? Icons.notifications_none
                              : Icons.notifications_active,
                        ),
                        title: Text(row['message'] as String),
                        subtitle: Text(localTime(row['created_at'])),
                        onTap: () => openNotification(row),
                      );
                    },
                  );
                }
                final items = data
                    .map(ServiceRequest.new)
                    .where((request) => request.archived == (tab == 1))
                    .toList();
                if (items.isEmpty)
                  return Center(
                    child: Text(
                      tab == 1
                          ? 'No completed requests.'
                          : 'No active requests.',
                    ),
                  );
                return ListView.builder(
                  padding: const EdgeInsets.only(bottom: 90),
                  itemCount: items.length,
                  itemBuilder: (context, index) {
                    final item = items[index];
                    return Card(
                      margin: const EdgeInsets.symmetric(
                        horizontal: 12,
                        vertical: 5,
                      ),
                      child: ListTile(
                        leading: const Icon(Icons.build_outlined),
                        title: Text(
                          item.description,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                        ),
                        subtitle: Text(
                          '${item.location}\n${displayLabel(item.status)} · ${displayLabel(item.data['priority'])} priority',
                        ),
                        trailing: const Icon(Icons.chevron_right),
                        onTap: () => open(item.id),
                      ),
                    );
                  },
                );
              },
            ),
      floatingActionButton: technician || tab != 0
          ? null
          : FloatingActionButton.extended(
              icon: const Icon(Icons.add),
              label: const Text('Report problem'),
              onPressed: () async {
                final saved = await Navigator.push<bool>(
                  context,
                  MaterialPageRoute(builder: (_) => RequestForm(widget.api)),
                );
                if (saved == true && mounted) refresh();
              },
            ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: tab,
        onDestinationSelected: (value) {
          if (value == tab) return;
          setState(() {
            tab = value;
            if (tab != 3) records = load();
          });
        },
        destinations: [
          NavigationDestination(
            icon: const Icon(Icons.assignment_outlined),
            label: technician ? 'Jobs' : 'Requests',
          ),
          const NavigationDestination(
            icon: Icon(Icons.history),
            label: 'History',
          ),
          const NavigationDestination(
            icon: Icon(Icons.notifications_outlined),
            label: 'Alerts',
          ),
          const NavigationDestination(
            icon: Icon(Icons.person_outline),
            label: 'Profile',
          ),
        ],
      ),
    );
  }
}

class Profile extends StatefulWidget {
  const Profile(this.api, {super.key});
  final Api api;
  @override
  State<Profile> createState() => _ProfileState();
}

class _ProfileState extends State<Profile> {
  final form = GlobalKey<FormState>();
  late final Map<String, TextEditingController> fields = {
    for (final key in ['first_name', 'last_name', 'email'])
      key: TextEditingController(text: widget.api.user?[key] as String? ?? ''),
  };
  bool busy = false;
  String? message;

  Future<void> submit(Future<void> Function() operation, [String? done]) async {
    setState(() {
      busy = true;
      message = null;
    });
    try {
      await operation();
      if (mounted) setState(() => message = done);
    } catch (failure) {
      if (mounted) setState(() => message = failure.toString());
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  void dispose() {
    for (final field in fields.values) {
      field.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Form(
    key: form,
    child: ListView(
      padding: const EdgeInsets.all(18),
      children: [
        Text(
          widget.api.user?['username'] as String? ?? '',
          style: Theme.of(context).textTheme.titleLarge,
        ),
        Text(displayLabel(widget.api.user?['role'])),
        for (final entry in fields.entries)
          Padding(
            padding: const EdgeInsets.only(top: 14),
            child: TextFormField(
              controller: entry.value,
              enabled: !busy,
              decoration: InputDecoration(labelText: displayLabel(entry.key)),
              validator: (value) =>
                  entry.key == 'email' &&
                      value!.isNotEmpty &&
                      !value.contains('@')
                  ? 'Enter a valid email'
                  : null,
            ),
          ),
        if (message != null)
          Padding(padding: const EdgeInsets.all(12), child: Text(message!)),
        const SizedBox(height: 16),
        FilledButton(
          onPressed: busy
              ? null
              : () {
                  if (form.currentState!.validate())
                    submit(
                      () => widget.api.updateProfile(
                        fields.map(
                          (key, field) => MapEntry(key, field.text.trim()),
                        ),
                      ),
                      'Profile saved.',
                    );
                },
          child: const Text('Save profile'),
        ),
        OutlinedButton(
          onPressed: busy ? null : () => submit(widget.api.signOut),
          child: const Text('Sign out'),
        ),
      ],
    ),
  );
}
