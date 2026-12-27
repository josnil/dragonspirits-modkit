# coding: utf-8
class DMenu::SaveLoad
  include DSModMapSource
end

class Game_System
  attr_accessor :ds_return
  def ds_flags
    @ds_flags ||= {}
  end
  def ds_state(slot)
    @ds_state ||= {}
    @ds_state[slot] ||= {}
  end
end

class Scene_Map
  alias ds_original_menu update_call_menu
  def update_call_menu
    if DSMods.profile && Input.trigger?(:F6) && !$game_map.interpreter.running? &&
        !$game_player.transfer? && !$game_player.vehicle && $game_player.movable? &&
        !$game_system.menu_disabled && !$game_party.recruit
      $game_map.interpreter.setup([RPG::EventCommand.new(971),RPG::EventCommand.new])
      return
    end
    ds_original_menu
  end
end

class Game_Interpreter
  def ds_say(text)
    text.scan(/.{1,23}/m).each_slice(3) do |lines|
      wait_for_message
      lines.each{|line|$game_message.add(line)}
      wait_for_message
    end
  end

  def ds_choose(text,labels)
    wait_for_message
    answer=nil
    $game_message.add(text)
    labels.each{|s|$game_message.choices << s}
    $game_message.choice_cancel_type=labels.size
    $game_message.choice_proc=proc{|i|answer=i}
    wait_for_message
    answer
  end

  def ds_warp(destination)
    Fiber.yield while $game_message.visible || $game_player.transfer?
    $game_temp.fade_type=0
    $game_player.reserve_transfer(*destination)
    Fiber.yield while $game_player.transfer?
  end

  def ds_enter(slot,id)
    map=DSMods.projects.fetch(slot)['maps'].find{|m|m['id']==id}
    unless DSMods.maps.key?($game_map.map_id)
      $game_system.ds_return=[$game_map.map_id,$game_player.x,$game_player.y,$game_player.direction]
    end
    ds_warp([DSMods.gid(slot,id),map['x'],map['y'],8])
  end

  def ds_return
    return ds_say('没有记录到来处。') unless $game_system.ds_return
    dest=$game_system.ds_return
    $game_system.ds_return=nil
    ds_warp(dest)
  end

  def command_971
    if DSMods.maps.key?($game_map.map_id)
      ds_return if ds_choose('要离开这片区域吗？',['返回来处','留在这里'])==0
      return
    end
    if $game_variables[134].is_a?(Array) || $game_switches[859] || $game_party.battle_members.compact.empty?
      return ds_say('请在获得自己的龙魂、能自由组队时再来。')
    end
    pages=DSMods.projects.values.select{|p|p['entry']>0}.each_slice(3).to_a
    return ds_say('没有可用的 MOD 入口。') if pages.empty?
    i=0
    loop do
      labels=pages[i].map{|p|p['title']}
      labels << '下一页' if pages.size>1
      labels << '取消'
      choice=ds_choose('想前往哪里？  在新地图按 F6 可返回。',labels)
      break if choice.nil? || choice==labels.size-1
      if p=pages[i][choice]
        ds_enter(p['slot'],p['entry'])
        break
      end
      i=(i+1)%pages.size
    end
  end

  def ds_battle(id)
    unless $game_party.battle_members.compact.any?{|c|c.alive?}
      ds_say('没有能够出战的龙魂。')
      return false
    end
    result=nil
    Scene_Battle.init_battle(0)
    BattleManager.setup(id,true,true)
    BattleManager.event_proc=proc{|n|result=n}
    SceneManager.call(Scene_Battle)
    Fiber.yield
    result==0
  end

  def command_970
    slot,id=@params
    return if DSMods.hook('stories',id,self,$game_system.ds_state(slot),slot)==false
    lines=DSMods.stories.fetch(id)['script'].split("\n")
    flags=$game_system.ds_flags
    won=false
    stack=[]
    active=true
    lines.each do |line|
      next if line.strip.empty?
      op,arg=line.strip.split(/ +/,2)
      key=[slot,arg]
      case op
      when '询问','若标记','若契约','若胜利'
        result=active && case op
        when '询问' then ds_choose(arg,['是','否'])==0
        when '若标记' then flags[key]
        when '若契约' then have_creature?(DSMods.gid(*DSMods.address(slot,arg)))
        when '若胜利' then won
        end
        stack << [active,result]
        active=result
      when '否则'
        active=stack.last[0] && !stack.last[1]
      when '结束'
        active=stack.pop[0]
      else
        next unless active
        case op
        when '说' then ds_say(arg)
        when '标记' then flags[key]=true
        when '清除' then flags.delete(key)
        when '停止' then break
        when '等待' then wait(arg.to_i)
        when '对战' then won=ds_battle(DSMods.gid(*DSMods.address(slot,arg)))
        when '赠送'
          rid=DSMods.gid(*DSMods.address(slot,arg))
          item=$data_holditems[rid] || $data_items[rid]
          $game_party.gain_item(item,1)
          ds_say("获得了「#{item.name}」。")
        when '传送'
          ds_enter(*DSMods.address(slot,arg))
          break
        when '返回'
          ds_return
          break
        else raise "Unknown command #{op}"
        end
      end
    end
  rescue StandardError => e
    DSMods.log("Story #{id}: #{e.inspect} #{e.backtrace.first(5).join(' ')}")
    ds_say('剧情执行失败。请查看 Mods/runtime.log。')
  end
end
