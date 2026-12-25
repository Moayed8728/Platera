import 'package:flutter/material.dart';

import 'admin_lists.dart';

/// Asks for the reason that is kept in the audit log; merchants see it on store
/// decisions.
Future<String?> askAdminReason(
  BuildContext context, {
  required String title,
  required String action,
  bool destructive = false,
}) => showDialog<String>(
  context: context,
  builder: (_) =>
      _ReasonDialog(title: title, action: action, destructive: destructive),
);

class _ReasonDialog extends StatefulWidget {
  const _ReasonDialog({
    required this.title,
    required this.action,
    required this.destructive,
  });

  final String title;
  final String action;
  final bool destructive;

  @override
  State<_ReasonDialog> createState() => _ReasonDialogState();
}

class _ReasonDialogState extends State<_ReasonDialog> {
  final _form = GlobalKey<FormState>();
  final _reason = TextEditingController();

  @override
  void dispose() {
    _reason.dispose();
    super.dispose();
  }

  void _submit() {
    if (_form.currentState!.validate()) {
      Navigator.pop(context, _reason.text.trim());
    }
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return AlertDialog(
      title: Text(widget.title),
      content: Form(
        key: _form,
        child: TextFormField(
          controller: _reason,
          autofocus: true,
          maxLength: 500,
          minLines: 2,
          maxLines: 4,
          decoration: const InputDecoration(
            labelText: 'Reason',
            helperText: 'Saved in the activity log.',
          ),
          validator: (value) =>
              (value ?? '').trim().isEmpty ? 'Enter a reason.' : null,
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          style: widget.destructive
              ? FilledButton.styleFrom(backgroundColor: scheme.error)
              : null,
          onPressed: _submit,
          child: Text(widget.action),
        ),
      ],
    );
  }
}

/// Runs an administrator change and reports the result.
Future<void> applyAdminChange(
  BuildContext context,
  Future<void> Function() change,
  String done,
  VoidCallback reload,
) async {
  final messenger = ScaffoldMessenger.of(context);
  try {
    await change();
    messenger.showSnackBar(SnackBar(content: Text(done)));
  } on Object catch (error) {
    messenger.showSnackBar(SnackBar(content: Text(adminMessage(error))));
  }
  reload();
}
