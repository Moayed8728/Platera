import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/routing/app_router.dart';
import 'package:platera/core/session/session.dart';
import 'package:platera/features/cognitive/data/cognitive_fixtures.dart';
import 'package:platera/features/cognitive/data/cognitive_providers.dart';
import 'package:platera/features/cognitive/data/cognitive_repository.dart';
import 'package:platera/features/cognitive/data/conversation.dart';
import 'package:platera/features/cognitive/recommendation.dart';

import 'cognitive_flow_test.dart' show TestCognitive, openAt, tapOn;

const path = '/customer/meals/conversation';

class TestConversations extends TestCognitive {
  TestConversations({bool on = true}) {
    if (on) memory = const ConversationMemory(enabled: true, version: 1);
  }

  bool missing = false;

  /// Searches with remembered facts; the double also asks itself in words.
  int get searches =>
      requests.where((request) => request.conversation != null).length;
  bool loseAnswer = false;
  Completer<void>? holdTurn;
  final keys = <String>[];
  final accepted = <bool>[];

  void _lose() {
    if (!loseAnswer) return;
    loseAnswer = false;
    throw const CognitiveFailure(CognitiveFailure.network);
  }

  @override
  Future<ConversationMemory> conversationMemory() async => missing
      ? throw const CognitiveFailure(CognitiveFailure.notProvided)
      : super.conversationMemory();

  @override
  Future<ConversationTurn> startConversation(
    String text,
    ConversationMemory consent,
    String idempotencyKey,
  ) async {
    keys.add(idempotencyKey);
    final turn = await super.startConversation(text, consent, idempotencyKey);
    await holdTurn?.future;
    _lose();
    return turn;
  }

  @override
  Future<Conversation> confirmConversation(
    Conversation conversation,
    String proposalId,
    String idempotencyKey, {
    required bool acceptSafetyChange,
  }) async {
    keys.add(idempotencyKey);
    accepted.add(acceptSafetyChange);
    final done = await super.confirmConversation(
      conversation,
      proposalId,
      idempotencyKey,
      acceptSafetyChange: acceptSafetyChange,
    );
    _lose();
    return done;
  }

  Future<Conversation> remembered(String text) async {
    final turn = await super.startConversation(text, memory, 'seed $text');
    return super.confirmConversation(
      turn.conversation,
      turn.proposal!.id,
      'seed confirm $text',
      acceptSafetyChange: false,
    );
  }
}

Future<void> say(WidgetTester tester, String text) async {
  await tester.ensureVisible(find.byType(TextField));
  await tester.enterText(find.byType(TextField), text);
  await tester.pumpAndSettle();
  await tapOn(tester, find.text('Send'));
}

Future<void> accept(WidgetTester tester) =>
    tapOn(tester, find.text('Use this and find meals'));

class RemainingQuestions extends TestConversations {
  @override
  Future<ConversationTurn> continueConversation(
    Conversation conversation,
    String text,
  ) async => ConversationTurn(
    conversation: Conversation(
      id: conversation.id,
      revision: conversation.revision + 1,
      expiresAt: conversation.expiresAt,
      facts: conversation.facts,
      openRestrictions: const ['DIET', 'EXCLUSION'],
    ),
  );
}

/// Answers with one body and records what the app sent.
class Recorder implements HttpClientAdapter {
  Recorder(this.body);
  Object? body;
  final sent = <RequestOptions>[];

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? stream,
    Future<void>? cancel,
  ) async {
    sent.add(options);
    return ResponseBody.fromString(
      jsonEncode(body),
      200,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

void main() {
  testWidgets('a follow-up is shown, accepted and searched', (tester) async {
    final server = TestConversations();
    await openAt(tester, path, cognitive: server);
    await say(tester, 'RM20 for 2');
    expect(find.text('Not set → RM 20.00'), findsOneWidget);
    expect(find.text('No allergy given in this conversation.'), findsOneWidget);
    expect(server.requests, isEmpty);
    await accept(tester);
    expect(find.textContaining('2 matches for RM 20.00'), findsOneWidget);

    await say(tester, 'make it RM30');
    expect(find.text('RM 20.00 → RM 30.00'), findsOneWidget);
    // Matches for the old budget are gone before the new one counts.
    expect(find.textContaining('matches for'), findsNothing);
    await accept(tester);
    expect(find.textContaining('2 matches for RM 30.00'), findsOneWidget);
    expect(find.text('2 people'), findsOneWidget);
    expect(server.requests.first.conversation, isNotNull);
    expect(server.requests.first.text, isEmpty);
    await tapOn(tester, find.text('Review basket').first);
    expect(find.textContaining('Allergens weren\'t checked'), findsOneWidget);
  });

  testWidgets('it is off by default and deletes everything when turned off', (
    tester,
  ) async {
    final server = TestConversations(on: false);
    await openAt(tester, path, cognitive: server);
    expect(find.text('Send'), findsNothing);
    expect(
      find.textContaining('allergies and diet for up to 2 hours'),
      findsOneWidget,
    );
    await tapOn(tester, find.byType(Switch));
    await say(tester, 'RM20 for 2');
    await tapOn(tester, find.text('All conversations'));
    expect(find.text('Nothing confirmed yet'), findsOneWidget);
    await tapOn(tester, find.byType(Switch));
    await tapOn(tester, find.text('Turn off and delete'));
    expect(server.memory.enabled, isFalse);
    expect(find.text('Send'), findsNothing);
  });

  testWidgets('an unanswered allergy always blocks the search', (tester) async {
    final server = TestConversations();
    await openAt(tester, path, cognitive: server);
    await say(tester, 'RM20 for 2');
    await accept(tester);
    final searches = server.searches;

    await say(tester, 'I have a food allergy');
    expect(find.text('One thing to settle first'), findsOneWidget);
    expect(find.textContaining('matches for'), findsNothing);
    expect(find.textContaining('No allergy given'), findsNothing);
    expect(find.text('Find meals'), findsNothing);
    // Another accepted change must not hide the question.
    await say(tester, 'make it RM30');
    expect(find.text('One thing to settle first'), findsOneWidget);

    await say(tester, 'allergic to peanuts');
    await accept(tester);
    expect(find.text('Allergy: Peanuts'), findsOneWidget);
    expect(server.searches, searches + 1);
    expect(find.text('Review basket'), findsNothing);
  });

  testWidgets('remaining inferred questions do not claim a user declaration', (
    tester,
  ) async {
    final server = RemainingQuestions();
    await openAt(tester, path, cognitive: server);
    await say(tester, 'RM20 for 2');
    await accept(tester);
    final searches = server.searches;
    await say(tester, 'allergic to milk');
    expect(find.textContaining('unresolved safety questions'), findsOneWidget);
    expect(find.textContaining('You mentioned'), findsNothing);
    expect(server.searches, searches);
    await tapOn(tester, find.text('Search without this restriction'));
    expect(
      find.textContaining('Confirmed restrictions will still apply'),
      findsOneWidget,
    );
    expect(find.textContaining('You mentioned'), findsNothing);
  });

  testWidgets('searching without a restriction needs a separate yes', (
    tester,
  ) async {
    final server = TestConversations();
    await openAt(tester, path, cognitive: server);
    await say(tester, 'RM20 for 2');
    await accept(tester);
    await say(tester, 'I have a food allergy');
    await tapOn(tester, find.text('Search without this restriction'));
    await tapOn(tester, find.text('Go back'));
    expect(find.text('One thing to settle first'), findsOneWidget);
    await tapOn(tester, find.text('Search without this restriction'));
    await tapOn(tester, find.text('Search without it'));
    expect(find.text('One thing to settle first'), findsNothing);
    expect(find.textContaining('2 matches'), findsOneWidget);
  });

  testWidgets('removing a restriction names it and asks first', (tester) async {
    final server = TestConversations();
    await openAt(tester, path, cognitive: server);
    await say(tester, 'RM20 for 2 without carrots');
    await accept(tester);
    expect(find.text('Leave out Carrots'), findsOneWidget);
    await say(tester, 'carrots are fine now');
    expect(find.text('Use this and find meals'), findsNothing);
    await tapOn(tester, find.text('Check this change'));
    expect(
      find.text('Leave out Carrots becomes nothing to avoid.'),
      findsOneWidget,
    );
    await tapOn(tester, find.text('Keep avoiding it'));
    expect(server.accepted, [false]);
    await tapOn(tester, find.text('Check this change'));
    await tapOn(tester, find.text('Yes, change it'));
    expect(server.accepted, [false, true]);
    expect(find.text('Leave out Carrots'), findsNothing);
  });

  testWidgets('an unclear message changes nothing', (tester) async {
    await openAt(tester, path, cognitive: TestConversations());
    await say(tester, 'RM20 for 2');
    await accept(tester);
    await say(tester, 'a bit more please');
    expect(find.text('PLATERA needs a clearer message'), findsOneWidget);
    expect(find.text('RM 20.00'), findsWidgets);
  });

  testWidgets('an unsent message hides older matches', (tester) async {
    await openAt(tester, path, cognitive: TestConversations());
    await say(tester, 'RM20 for 2');
    await accept(tester);
    await tester.ensureVisible(find.byType(TextField));
    await tester.enterText(find.byType(TextField), 'allergic to eggs');
    await tester.pumpAndSettle();
    expect(find.text('Message not sent yet'), findsOneWidget);
    expect(find.text('Review basket'), findsNothing);
  });

  testWidgets('a lost answer is retried with the same key', (tester) async {
    final server = TestConversations()..loseAnswer = true;
    await openAt(tester, path, cognitive: server);
    await say(tester, 'RM20 for 2');
    expect(find.textContaining('Can\'t reach PLATERA'), findsOneWidget);
    // The typed text is still there.
    await tapOn(tester, find.text('Send'));
    expect(server.keys.toSet(), hasLength(1));
    expect(await server.conversations(), hasLength(1));

    server.loseAnswer = true;
    await accept(tester);
    await accept(tester);
    expect(server.keys.toSet(), hasLength(2));
    expect((await server.conversations()).single.revision, 1);
    expect(find.textContaining('2 matches'), findsOneWidget);
  });

  testWidgets('an allergy stays in its own conversation', (tester) async {
    final server = TestConversations();
    await server.remembered('RM20 for 2 allergic to peanuts');
    await openAt(tester, path, cognitive: server);
    await tapOn(tester, find.textContaining('Allergy: Peanuts'));
    expect(find.textContaining('No allergy given'), findsNothing);
    await tapOn(tester, find.text('All conversations'));
    await say(tester, 'RM30 for 2');
    expect(find.text('No allergy given in this conversation.'), findsOneWidget);
    expect(find.text('Allergy: Peanuts'), findsNothing);
  });

  testWidgets('three is the limit, and the customer picks and deletes', (
    tester,
  ) async {
    final server = TestConversations();
    await server.remembered('RM20 for 2');
    await server.remembered('RM30 for 3');
    await server.remembered('RM40 for 4');
    await openAt(tester, path, cognitive: server);
    expect(find.text('You have 3 conversations'), findsOneWidget);
    expect(find.text('Send'), findsNothing);
    await tapOn(tester, find.byTooltip('Delete conversation').first);
    await tapOn(tester, find.text('Delete'));
    expect(find.text('Send'), findsOneWidget);
    await tapOn(tester, find.text('RM 30.00 · 3 people'));
    expect(find.text('What PLATERA remembers'), findsOneWidget);
    await tapOn(tester, find.text('Start over'));
    await tapOn(tester, find.text('Delete'));
    expect(await server.conversations(), hasLength(1));
  });

  testWidgets('an ended conversation fills nothing in', (tester) async {
    final server = TestConversations();
    await openAt(tester, path, cognitive: server);
    await say(tester, 'RM20 for 2');
    await accept(tester);
    server.endConversation((await server.conversations()).single.id);
    await say(tester, 'make it RM30');
    expect(find.textContaining('This conversation has ended'), findsOneWidget);
    expect(find.text('What PLATERA remembers'), findsNothing);
    expect(find.text('RM 20.00'), findsNothing);
    expect(find.text('Review basket'), findsNothing);
  });

  testWidgets('a change on another phone is shown, not overwritten', (
    tester,
  ) async {
    final server = TestConversations();
    await openAt(tester, path, cognitive: server);
    await say(tester, 'RM20 for 2');
    await accept(tester);
    final here = (await server.conversations()).single;
    final turn = await server.continueConversation(here, 'make it RM50');
    await server.confirmConversation(
      here,
      turn.proposal!.id,
      'other phone',
      acceptSafetyChange: false,
    );
    await say(tester, 'make it RM30');
    expect(find.textContaining('This conversation changed'), findsOneWidget);
    expect(find.text('RM 50.00'), findsOneWidget);
    // Not lost: the message can be sent again.
    expect(
      tester.widget<TextField>(find.byType(TextField)).controller!.text,
      'make it RM30',
    );
  });

  testWidgets('turned off on another phone during a message', (tester) async {
    final server = TestConversations();
    await openAt(tester, path, cognitive: server);
    await say(tester, 'RM20 for 2');
    await accept(tester);
    await server.setConversationMemory(server.memory, enabled: false);
    await say(tester, 'make it RM30');
    expect(find.text('What PLATERA remembers'), findsNothing);
    expect(find.textContaining('Remembering is off'), findsOneWidget);
    expect(server.memory.enabled, isFalse);
  });

  testWidgets('a late answer never reaches the next customer', (tester) async {
    final server = TestConversations()..holdTurn = Completer();
    final container = await openAt(tester, path, cognitive: server);
    await tester.enterText(find.byType(TextField), 'RM20 for 2');
    await tester.tap(find.text('Send'));
    await tester.pump();
    await container.read(sessionProvider.notifier).signOut();
    server.holdTurn!.complete();
    await tester.pumpAndSettle();
    expect(container.read(assistantProvider).request, isNull);
    expect(find.text('What PLATERA remembers'), findsNothing);
  });

  testWidgets('several days ask for the needs again and name what is lost', (
    tester,
  ) async {
    final server = TestConversations();
    await openAt(tester, path, cognitive: server);
    await say(tester, 'RM40 for 2, 3 days, allergic to peanuts');
    await tapOn(tester, find.text('Use this'));
    await say(tester, 'without carrots');
    await tapOn(tester, find.text('Use this'));
    expect(server.requests, isEmpty);
    await tapOn(tester, find.text('Plan 3 days'));
    expect(find.textContaining('• Leave out Carrots'), findsOneWidget);
    await tapOn(tester, find.text('Plan without them'));
    await tapOn(tester, find.text('Confirm the allergies and diet.'));
    await tapOn(tester, find.textContaining('are right for everyone eating'));
    // Only the storage notice is still open.
    await tapOn(tester, find.text('Accept how your needs are stored.'));
  });

  testWidgets('Meals offers it only when the server has it', (tester) async {
    final server = TestConversations()..missing = true;
    await openAt(tester, '/customer/meals', cognitive: server);
    expect(find.text('Pantry', skipOffstage: false), findsOneWidget);
    expect(find.text('Conversations', skipOffstage: false), findsNothing);
  });

  testWidgets('a narrow phone keeps "Conversations" on one line', (
    tester,
  ) async {
    tester.view.devicePixelRatio = 1;
    tester.view.physicalSize = const Size(320, 720);
    addTearDown(tester.view.reset);
    await openAt(tester, '/customer/meals', cognitive: TestConversations());
    double height(String title) =>
        tester.getSize(find.text(title, skipOffstage: false)).height;
    expect(height('Conversations'), height('Pantry'));
  });

  for (final (width, scale) in [(320.0, 2.0), (1000.0, 1.0)]) {
    testWidgets('fits $width px at ${scale}x text', (tester) async {
      tester.view.devicePixelRatio = 1;
      tester.view.physicalSize = Size(width, 720);
      tester.platformDispatcher.textScaleFactorTestValue = scale;
      addTearDown(tester.view.reset);
      addTearDown(tester.platformDispatcher.clearAllTestValues);
      final server = TestConversations();
      await server.remembered('RM20 for 2 without carrots');
      final container = await openAt(
        tester,
        '/customer/meals',
        cognitive: server,
      );
      await tapOn(tester, find.text('Conversations'));
      expect(tester.takeException(), isNull);
      await tapOn(tester, find.textContaining('RM 20.00'));
      await say(tester, 'allergic to peanuts');
      await tapOn(tester, find.text('Search without this restriction'));
      expect(tester.takeException(), isNull);
      container.read(routerProvider).go('/customer/meals');
      await tester.pumpAndSettle();
    });
  }

  group('contract', () {
    final examples = jsonDecode(
      File('../docs/contracts/fixtures/conversation-context.json')
          .readAsStringSync(),
    ) as Map<String, dynamic>;
    Map<String, dynamic> part(String name, String side) =>
        (examples[name] as Map<String, dynamic>)[side] as Map<String, dynamic>;

    late Recorder server;
    late DioCognitiveRepository java;
    setUp(() {
      server = Recorder(null);
      java = DioCognitiveRepository(
        Dio(BaseOptions(baseUrl: 'http://localhost'))
          ..httpClientAdapter = server,
      );
    });

    test('requests and answers match the shared examples', () async {
      server.body = part('confirmation', 'response');
      final now = await java.conversation('one');
      expect(now.facts.budget, '30.00');

      server.body = part('unclear', 'response');
      final unclear = await java.continueConversation(
        now,
        'make it a bit more',
      );
      expect(server.sent.last.data, part('unclear', 'request'));
      expect(unclear.proposal, isNull);

      server.body = part('restrictionRemoved', 'response');
      final removed = await java.continueConversation(
        now,
        'broccoli is fine now',
      );
      expect(removed.proposal!.relaxes, isTrue);

      server.body = part('allergyNamed', 'response');
      final allergy = await java.startConversation(
        'RM20 for 2 without broccoli',
        const ConversationMemory(enabled: true, version: 1),
        'key',
      );
      expect(server.sent.last.data, part('create', 'request'));
      expect(server.sent.last.headers['Idempotency-Key'], 'key');
      expect(allergy.conversation.openRestrictions, ['ALLERGY']);

      server.body = part('dropOpenRestriction', 'response');
      expect((await java.dropOpenRestrictions(now, 'k')).revision, 3);
      expect(server.sent.last.data, part('dropOpenRestriction', 'request'));

      server.body = part('list', 'response');
      expect(await java.conversations(), hasLength(1));
      expect(
        MealRequest.conversation((id: now.id, revision: 2)).toJson(),
        part('recommendation', 'request'),
      );
    });

    test('answers that cannot be shown truthfully are refused', () async {
      final body = jsonDecode(
        jsonEncode(part('restrictionRemoved', 'response')),
      ) as Map<String, dynamic>;
      final change =
          ((body['proposal'] as Map<String, dynamic>)['changes']
                      as List<dynamic>)
                  .single
              as Map<String, dynamic>;
      // Even when the flag is wrong, dropping a food still asks.
      change['relaxesRestriction'] = false;
      expect(ConversationTurn.fromJson(body).proposal!.relaxes, isTrue);
      change['field'] = 'allergies';
      change['after'] = ['kiwi'];
      expect(() => ConversationTurn.fromJson(body), throwsFormatException);
      change['field'] = 'something_new';
      expect(() => ConversationTurn.fromJson(body), throwsFormatException);
      body['proposal'] = null;
      expect(() => ConversationTurn.fromJson(body), throwsFormatException);
    });
  });

  test('the preview never answers for an open restriction', () async {
    final server = SyntheticCognitiveRepository()
      ..memory = const ConversationMemory(enabled: true, version: 1);
    final turn = await server.startConversation('halal', server.memory, 'k');
    await expectLater(
      server.recommend(
        MealRequest.conversation((id: turn.conversation.id, revision: 0)),
      ),
      throwsA(isA<CognitiveFailure>()),
    );
  });
}
